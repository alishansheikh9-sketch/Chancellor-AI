# Phase 15 — Human-in-the-Loop Approval Workflow

1. **Proposal:** User submits a mutation instruction (e.g., *"Propose updating stock for product ID 1 by +1 with reason Demo restock"*). LangGraph invokes `propose_update_stock` (or `propose_record_sale`, `propose_register_imei`, `propose_create_exchange`).
2. **Server Validation & Pause:** `approval_service.create_pending_approval()` validates the requesting user's role and Pydantic arguments against live SQLite, stores `validated_args_json`, sets `expires_at = created_at + 30 min`, and logs `AGENT_APPROVAL_CREATED` in `audit_logs`. **No database mutation occurs yet.**
3. **Review (`ADMIN` / `MANAGER`):** Authorized reviewer inspects the pending approval in the Staff Portal (`Agent Assistant -> Pending Approvals`) or via `GET /agent/approvals`.
4. **Approve (`POST /agent/approvals/{id}/approve`):**
   - Re-checks `ADMIN`/`MANAGER` role.
   - Rejects non-pending records (`409 Conflict` replay protection) and expired records (`410 Gone`).
   - Executes **only** the server-stored `validated_args_json` through the existing Phase 12 route handlers (`record_sale`, `update_stock`, `register_imei`, `create_exchange`, `delete_product`). Client-supplied tampering fields in the approve request body are ignored.
   - On failure (e.g., stock became insufficient), rolls back transaction and marks status `failed`.
5. **Reject (`POST /agent/approvals/{id}/reject`):** Marks status `rejected`, logs `AGENT_APPROVAL_REJECTED`, and blocks any future approve replay (`409`).
