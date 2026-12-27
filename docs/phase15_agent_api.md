# Phase 15 — Agent API Reference (`backend/routes/agent.py`)

All endpoints require a valid `Authorization: Bearer <JWT>` token.

| Method | Path | Permitted Roles | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/agent/status` | `ADMIN`, `MANAGER`, `STAFF`, `VIEWER` | Returns permitted tools for the user's role and `can_approve` flag |
| `POST` | `/agent/run` | `ADMIN`, `MANAGER`, `STAFF`, `VIEWER` | Executes LangGraph workflow (`completed`, `needs_approval`, or `failed`) |
| `GET` | `/agent/executions` | `ADMIN`/`MANAGER` (all); `STAFF`/`VIEWER` (own) | Lists persisted `AgentExecution` records |
| `POST` | `/agent/approvals` | `ADMIN`, `MANAGER`, `STAFF` | Directly creates a validated pending approval |
| `GET` | `/agent/approvals` | `ADMIN`/`MANAGER` (all); `STAFF` (own) | Lists approval records (IMEIs masked for non-`ADMIN`) |
| `GET` | `/agent/approvals/{approval_id}` | `ADMIN`/`MANAGER` (all); `STAFF` (own only) | Fetches a single approval (`403` on cross-user `STAFF` access) |
| `POST` | `/agent/approvals/{approval_id}/approve` | `ADMIN`, `MANAGER` | Approves & executes stored `validated_args_json` (`409` replay, `410` expired) |
| `POST` | `/agent/approvals/{approval_id}/reject` | `ADMIN`, `MANAGER` | Marks approval `rejected` and blocks future execution |

## Example: `POST /agent/run`
```json
{
  "instruction": "Compare product ID 1 and product ID 8",
  "idempotency_key": "agent-demo-001"
}
```
Response:
```json
{
  "execution_id": "exec-2f1b43713ff9",
  "status": "completed",
  "message": "Apple iPhone 15 Pro Max is priced at Rs. 445,000 PKR (2 units) and Samsung Galaxy S24 Ultra is Rs. 385,000 PKR (2 units).",
  "tool_calls": [{"tool": "compare_products", "args": {"product_ids": [1, 8]}, "status": "ok"}],
  "model_backend": "finetuned",
  "latency_s": 12.442
}
```
