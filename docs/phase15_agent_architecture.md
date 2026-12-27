# Phase 15 — Agentic AI Architecture (`Chancellor AI`)

**Date:** 27 December 2026  
**Status:** Completed (Backend, LangGraph, Human Approval & Frontend Integrated)

## 1. High-Level Flow
```text
React Staff Portal (AgentAssistantSection.jsx)
        │  POST /agent/run (Bearer JWT)
        ▼
FastAPI (backend/routes/agent.py) ──► server-verified User & Role
        │
        ▼
Agent Service (backend/services/agent_service.py)
  ├─ Input validation, idempotency_key deduplication, safety/SQL/IMEI guards
  ├─ Role-scoped tool selection (agents/tools.py:get_tools_for_role)
  └─ Timeout (AGENT_TIMEOUT_SEC=75s) + Max iterations (AGENT_MAX_ITERATIONS=6)
        │
        ▼
LangGraph StateGraph (agents/graph.py)
  ├─ [agent_node] ──► models/llm_service.py (LoRA :11435 -> Ollama qwen3:4b :11434)
  └─ [tools_node]
        ├─ Read-only / Report tools ──► live SQLite & ChromaDB ──► back to [agent_node]
        └─ Write-proposal tools (`propose_*`) ──► END (creates AgentApproval: pending)
```

## 2. Database Additions (`backend/models.py`)
- **`agent_executions`**: Stores `execution_id`, `idempotency_key`, `user_id`, `username`, `user_role`, `instruction`, `status` (`completed`/`needs_approval`/`failed`), `message`, `tool_calls_json`, `result_data_json`, `approval_id`, `model_backend`, `latency_s`, `created_at`.
- **`agent_approvals`**: Stores `approval_id`, `execution_id`, requesting user/role, `proposed_action`, server-validated `validated_args_json`, `summary`, `status` (`pending`/`approved_executed`/`rejected`/`expired`/`failed`), approving user, `decision_note`, `execution_result_json`, `created_at`, `expires_at`, `decided_at`.

## 3. Model & RAG Reuse
- Reuses `models/llm_service.py` (`chancellor-qwen3-4b-lora` on `:11435` with automatic `qwen3:4b` Ollama fallback on `:11434`). Zero extra LLM weights are loaded into the RTX 5060 8GB VRAM.
- `rag_search` cross-checks ChromaDB semantic hits against live SQLite `Product` rows so prices and stock never come from stale embeddings.
