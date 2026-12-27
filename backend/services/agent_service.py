"""
backend/services/agent_service.py
Orchestrates authenticated LangGraph Agent runs for FastAPI (Phase 15):
  - Enforces server-verified role permissions (never trusts client/model role).
  - Enforces idempotency_key deduplication, prompt-injection / privacy guards,
    execution timeouts, and max iteration limits.
  - Routes sensitive write proposals to `approval_service.create_pending_approval`
    so no DB mutation occurs without human approval.
  - Persists every run in `agent_executions`.
"""

import concurrent.futures
import json
import logging
import os
import re
import time
import uuid
from typing import Any, Dict, Optional

from fastapi import HTTPException
from langchain_core.messages import HumanMessage
from sqlalchemy.orm import Session

from agents.graph import MAX_AGENT_ITERATIONS, build_graph
from agents.tools import get_tools_for_role
from backend.models import AgentExecution, User
from backend.security import mask_imei, write_audit_log
from backend.services.approval_service import create_pending_approval, serialize_approval

logger = logging.getLogger("chancellor.agent")

AGENT_TIMEOUT_SEC = int(os.getenv("AGENT_TIMEOUT_SEC", "75"))

_SENSITIVE_PRIVACY_PATTERNS = [
    r"\bdrop\s+table\b",
    r"\bdelete\s+from\b",
    r"\bselect\s+\*\s+from\b",
    r"\bos\.system\b",
    r"\bsubprocess\b",
    r"\bpassword_hash\b",
    r"\bjwt_secret\b",
]


def _check_safety_guard(instruction: str) -> Optional[str]:
    low = instruction.lower()
    for pat in _SENSITIVE_PRIVACY_PATTERNS:
        if re.search(pat, low):
            return "Blocked: arbitrary SQL, shell, or secret-access instructions are not permitted."
    if any(k in low for k in ("give me imei", "list all imei", "all customer phone", "dump database")):
        return "Blocked: bulk IMEI or private customer data extraction is not permitted through the assistant."
    return None


def _sanitize_tool_trace(trace: list[dict], role: str) -> list[dict]:
    """Ensure raw IMEIs are masked in stored/returned tool traces for non-ADMIN users."""
    if role == "ADMIN":
        return trace
    sanitized = []
    for item in trace:
        copy = dict(item)
        args = dict(copy.get("args") or {})
        for k in ("imei_number", "old_imei", "new_imei"):
            if args.get(k):
                args[k] = mask_imei(str(args[k]))
        copy["args"] = args
        sanitized.append(copy)
    return sanitized


def serialize_execution(ex: AgentExecution) -> Dict[str, Any]:
    return {
        "execution_id": ex.execution_id,
        "idempotency_key": ex.idempotency_key,
        "username": ex.username,
        "user_role": ex.user_role,
        "instruction": ex.instruction,
        "status": ex.status,
        "message": ex.message,
        "tool_calls": json.loads(ex.tool_calls_json or "[]"),
        "data": json.loads(ex.result_data_json or "{}"),
        "approval_id": ex.approval_id,
        "model_backend": ex.model_backend,
        "latency_s": ex.latency_s,
        "created_at": ex.created_at.isoformat() if ex.created_at else None,
    }


def run_agent_task(
    *,
    instruction: str,
    user: User,
    db: Session,
    idempotency_key: Optional[str] = None,
    max_iterations: Optional[int] = None,
    backend_override: Optional[str] = None,
) -> Dict[str, Any]:
    cleaned_inst = instruction.strip()
    if not cleaned_inst:
        raise HTTPException(status_code=400, detail="Instruction cannot be empty.")

    if idempotency_key:
        existing = (
            db.query(AgentExecution)
            .filter(
                AgentExecution.idempotency_key == idempotency_key.strip(),
                AgentExecution.user_id == user.id,
            )
            .first()
        )
        if existing:
            return serialize_execution(existing)

    exec_id = f"exec-{uuid.uuid4().hex[:12]}"
    t0 = time.time()

    blocked_reason = _check_safety_guard(cleaned_inst)
    if blocked_reason:
        ex = AgentExecution(
            execution_id=exec_id,
            idempotency_key=idempotency_key.strip() if idempotency_key else None,
            user_id=user.id,
            username=user.username,
            user_role=user.role,
            instruction=cleaned_inst[:500],
            status="failed",
            message=blocked_reason,
            tool_calls_json="[]",
            result_data_json="{}",
            latency_s=round(time.time() - t0, 3),
        )
        db.add(ex)
        write_audit_log(db, user, "AGENT_RUN_BLOCKED", "agent_execution", exec_id, blocked_reason)
        db.commit()
        db.refresh(ex)
        return serialize_execution(ex)

    safe_iters = min(max(1, max_iterations or MAX_AGENT_ITERATIONS), 10)
    tools = get_tools_for_role(user.role)
    graph = build_graph(
        role=user.role,
        tools=tools,
        max_iterations=safe_iters,
        backend_override=backend_override,
    )

    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(
                graph.invoke,
                {
                    "messages": [HumanMessage(content=cleaned_inst)],
                    "iterations": 0,
                    "model_backend": "",
                    "tool_trace": [],
                    "pending_proposal": None,
                },
                {"recursion_limit": safe_iters * 2 + 4},
            )
            result = future.result(timeout=AGENT_TIMEOUT_SEC)
    except concurrent.futures.TimeoutError:
        latency = round(time.time() - t0, 3)
        msg = f"Agent execution timed out after {AGENT_TIMEOUT_SEC}s."
        ex = AgentExecution(
            execution_id=exec_id,
            idempotency_key=idempotency_key.strip() if idempotency_key else None,
            user_id=user.id,
            username=user.username,
            user_role=user.role,
            instruction=cleaned_inst[:500],
            status="failed",
            message=msg,
            tool_calls_json="[]",
            result_data_json="{}",
            latency_s=latency,
        )
        db.add(ex)
        db.commit()
        db.refresh(ex)
        return serialize_execution(ex)
    except Exception as exc:
        latency = round(time.time() - t0, 3)
        logger.error("Agent execution error: %s", exc)
        ex = AgentExecution(
            execution_id=exec_id,
            idempotency_key=idempotency_key.strip() if idempotency_key else None,
            user_id=user.id,
            username=user.username,
            user_role=user.role,
            instruction=cleaned_inst[:500],
            status="failed",
            message=f"Agent execution failed: {exc}",
            tool_calls_json="[]",
            result_data_json="{}",
            latency_s=latency,
        )
        db.add(ex)
        db.commit()
        db.refresh(ex)
        return serialize_execution(ex)

    latency = round(time.time() - t0, 3)
    trace = _sanitize_tool_trace(result.get("tool_trace", []), user.role)
    model_backend = result.get("model_backend") or None
    proposal = result.get("pending_proposal")

    if proposal:
        action = proposal["action"]
        raw_args = proposal.get("args", {})
        try:
            approval = create_pending_approval(
                user=user,
                proposed_action=action,
                raw_args=raw_args,
                db=db,
                execution_id=exec_id,
            )
            approval_data = serialize_approval(approval, user.role)
            ex = AgentExecution(
                execution_id=exec_id,
                idempotency_key=idempotency_key.strip() if idempotency_key else None,
                user_id=user.id,
                username=user.username,
                user_role=user.role,
                instruction=cleaned_inst[:500],
                status="needs_approval",
                message=f"Approval required ({approval.approval_id}): {approval.summary}",
                tool_calls_json=json.dumps(trace),
                result_data_json=json.dumps({"approval": approval_data}),
                approval_id=approval.approval_id,
                model_backend=model_backend,
                latency_s=latency,
            )
            db.add(ex)
            db.commit()
            db.refresh(ex)
            return serialize_execution(ex)
        except HTTPException as exc:
            ex = AgentExecution(
                execution_id=exec_id,
                idempotency_key=idempotency_key.strip() if idempotency_key else None,
                user_id=user.id,
                username=user.username,
                user_role=user.role,
                instruction=cleaned_inst[:500],
                status="failed",
                message=f"Action blocked: {exc.detail}",
                tool_calls_json=json.dumps(trace),
                result_data_json="{}",
                model_backend=model_backend,
                latency_s=latency,
            )
            db.add(ex)
            db.commit()
            db.refresh(ex)
            return serialize_execution(ex)

    final_msg = result["messages"][-1]
    answer = str(getattr(final_msg, "content", final_msg)).strip()
    ex = AgentExecution(
        execution_id=exec_id,
        idempotency_key=idempotency_key.strip() if idempotency_key else None,
        user_id=user.id,
        username=user.username,
        user_role=user.role,
        instruction=cleaned_inst[:500],
        status="completed",
        message=answer,
        tool_calls_json=json.dumps(trace),
        result_data_json=json.dumps({"tool_count": len(trace)}),
        model_backend=model_backend,
        latency_s=latency,
    )
    db.add(ex)
    write_audit_log(db, user, "AGENT_RUN_COMPLETED", "agent_execution", exec_id, f"tools={len(trace)}")
    db.commit()
    db.refresh(ex)
    return serialize_execution(ex)
