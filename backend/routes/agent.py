"""
backend/routes/agent.py
FastAPI Agent API & Human-in-the-Loop Approval Endpoints (Phase 15):
  POST /agent/run
  GET  /agent/status
  GET  /agent/executions
  POST /agent/approvals
  GET  /agent/approvals
  GET  /agent/approvals/{approval_id}
  POST /agent/approvals/{approval_id}/approve
  POST /agent/approvals/{approval_id}/reject
"""

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from agents.tools import get_tools_for_role
from backend.database import get_db
from backend.models import AgentApproval, AgentExecution, User
from backend.security import require_roles
from backend.services.agent_service import run_agent_task, serialize_execution
from backend.services.approval_service import (
    approve_and_execute,
    create_pending_approval,
    reject_approval,
    serialize_approval,
)

router = APIRouter(prefix="/agent", tags=["Agentic AI"])


class AgentRunRequest(BaseModel):
    instruction: str = Field(..., min_length=1, max_length=2000)
    idempotency_key: Optional[str] = Field(default=None, max_length=100)
    max_iterations: Optional[int] = Field(default=None, ge=1, le=10)


class ApprovalCreateRequest(BaseModel):
    proposed_action: str = Field(..., min_length=3, max_length=60)
    arguments: Dict[str, Any] = Field(default_factory=dict)


class ApprovalDecisionRequest(BaseModel):
    decision_note: Optional[str] = Field(default=None, max_length=300)


@router.get("/status", summary="Agentic AI status and permitted tools for current user")
def agent_status(user: User = Depends(require_roles("ADMIN", "MANAGER", "STAFF", "VIEWER"))):
    tools = get_tools_for_role(user.role)
    return {
        "status": "ready",
        "username": user.username,
        "role": user.role,
        "permitted_tools": [t.name for t in tools],
        "can_approve": user.role in ("ADMIN", "MANAGER"),
    }


@router.post("/run", summary="Run authenticated LangGraph agent workflow")
def run_agent(
    request: AgentRunRequest,
    user: User = Depends(require_roles("ADMIN", "MANAGER", "STAFF", "VIEWER")),
    db: Session = Depends(get_db),
):
    return run_agent_task(
        instruction=request.instruction,
        user=user,
        db=db,
        idempotency_key=request.idempotency_key,
        max_iterations=request.max_iterations,
    )


@router.get("/executions", summary="List agent execution history (scoped by role)")
def list_executions(
    limit: int = Query(default=25, ge=1, le=100),
    user: User = Depends(require_roles("ADMIN", "MANAGER", "STAFF", "VIEWER")),
    db: Session = Depends(get_db),
):
    q = db.query(AgentExecution)
    if user.role not in ("ADMIN", "MANAGER"):
        q = q.filter(AgentExecution.user_id == user.id)
    rows = q.order_by(AgentExecution.id.desc()).limit(limit).all()
    return {"executions": [serialize_execution(r) for r in rows]}


@router.post("/approvals", status_code=201, summary="Create a pending human-approval request")
def create_approval(
    request: ApprovalCreateRequest,
    user: User = Depends(require_roles("ADMIN", "MANAGER", "STAFF")),
    db: Session = Depends(get_db),
):
    apr = create_pending_approval(
        user=user,
        proposed_action=request.proposed_action,
        raw_args=request.arguments,
        db=db,
    )
    return serialize_approval(apr, user.role)


@router.get("/approvals", summary="List pending/decided approvals (scoped by role)")
def list_approvals(
    status: Optional[str] = Query(default=None),
    limit: int = Query(default=30, ge=1, le=100),
    user: User = Depends(require_roles("ADMIN", "MANAGER", "STAFF")),
    db: Session = Depends(get_db),
):
    q = db.query(AgentApproval)
    if user.role not in ("ADMIN", "MANAGER"):
        q = q.filter(AgentApproval.requesting_user_id == user.id)
    if status:
        q = q.filter(AgentApproval.status == status)
    rows = q.order_by(AgentApproval.id.desc()).limit(limit).all()
    return {"approvals": [serialize_approval(r, user.role) for r in rows]}


@router.get("/approvals/{approval_id}", summary="Get a single approval record")
def get_approval(
    approval_id: str,
    user: User = Depends(require_roles("ADMIN", "MANAGER", "STAFF")),
    db: Session = Depends(get_db),
):
    apr = db.query(AgentApproval).filter(AgentApproval.approval_id == approval_id).first()
    if not apr:
        raise HTTPException(status_code=404, detail=f"Approval '{approval_id}' not found.")
    if user.role not in ("ADMIN", "MANAGER") and apr.requesting_user_id != user.id:
        raise HTTPException(status_code=403, detail="Cross-user access denied for this approval.")
    return serialize_approval(apr, user.role)


@router.post("/approvals/{approval_id}/approve", summary="Approve and execute a pending agent action")
def approve_action(
    approval_id: str,
    request: ApprovalDecisionRequest = ApprovalDecisionRequest(),
    user: User = Depends(require_roles("ADMIN", "MANAGER")),
    db: Session = Depends(get_db),
):
    apr = approve_and_execute(
        approval_id=approval_id,
        approver=user,
        decision_note=request.decision_note,
        db=db,
    )
    return serialize_approval(apr, user.role)


@router.post("/approvals/{approval_id}/reject", summary="Reject a pending agent action")
def reject_action(
    approval_id: str,
    request: ApprovalDecisionRequest = ApprovalDecisionRequest(),
    user: User = Depends(require_roles("ADMIN", "MANAGER")),
    db: Session = Depends(get_db),
):
    apr = reject_approval(
        approval_id=approval_id,
        approver=user,
        decision_note=request.decision_note,
        db=db,
    )
    return serialize_approval(apr, user.role)
