# Phase 15 — Test Report

## 1. Executed Suites & Results

| Suite | Scope | Passed | Failed | Skipped |
| :--- | :--- | :---: | :---: | :---: |
| `tests/test_phase15_agent.py` | Auth, 10 tools, multi-step workflow, idempotency, Ollama fallback, RBAC, human approval (approve/reject/expiry/replay/tamper/rollback), SQL/privacy guards | **11** | 0 | 0 |
| `frontend/tests/agent.test.mjs` | `api.runAgent`, `approveAgentAction`, `rejectAgentAction`, role gating & `ConfirmDialog` | **3** | 0 | 0 |
| `frontend/tests/client.test.mjs` | Frontend API client & secret scan | **9** | 0 | 0 |
| `npm.cmd run lint` & `npm.cmd run build` | Frontend lint (`0` errors) & production Vite build | **PASS** | 0 | 0 |
| Live HTTP E2E (`127.0.0.1:8000` + `:5173`) | RAG `/chat` regression, read-only Agent (`compare_products`), Agent proposal -> Manager approve, `n=3` concurrency | **PASS** | 0 | 0 |
| Browser Subagent Visual QA (`flash`) | Interactive Chromium UI click-through | — | — | **Blocked (429 quota)** |

## 2. Demonstrated Workflows (Observed Output)
- **Multi-step read-only (`POST /agent/run`):** `Compare product ID 1 and product ID 8` → `status=completed`, `tools=['compare_products']`, `backend=finetuned`, `12.442s`.
- **Sensitive proposal → approval:** `Propose updating stock for product ID 1 by +1...` → `status=needs_approval`, `approval_id=apr-6a4cd55f9e55` (`1.937s`) → `POST /agent/approvals/apr-6a4cd55f9e55/approve` → `status=approved_executed` (`0.024s`).
- **Existing RAG `/chat` regression:** `What is the price of iPhone 15?` → `11.304s`, grounded `Rs. 250,000 PKR` response.
