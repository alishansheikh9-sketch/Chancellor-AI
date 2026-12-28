# Chancellor AI — Testing & Results Summary

## 1. Phase-Wise Verification Matrix

| Phase | Suite / Check | Result | Scope |
| :--- | :--- | :---: | :--- |
| **Phase 10** | `rag/test_phase10.py` | **32/32 + 3/3 PASS** | RAG retrieval, live SQLite price/stock override, ChromaDB sync, Ollama fallback |
| **Phase 11** | `tests/test_phase11.py` | **18/18 PASS** | `/health`, `/model/status`, `/model/info`, GPU telemetry, OOM/timeout fallback, worker lifecycle |
| **Phase 12** | `tests/test_phase12.py` | **17/17 PASS** | Isolated-DB Product CRUD, stock logs, IMEI masking, atomic sales, idempotency, exchanges, backup |
| **Phase 12** | `tests/test_phase12_rbac_spotcheck.py` | **12/12 PASS** | `ADMIN`, `MANAGER`, `STAFF`, `VIEWER`, `ANONYMOUS` enforcement + rate limit (`429`) |
| **Phase 13** | `frontend/tests/client.test.mjs` | **9/9 PASS** | API client, JWT lifecycle, error normalization, secret-free build check |
| **Phase 14** | `tests/test_phase14_comprehensive.py` | **17/17 PASS** | Real DB read-only audit, JWT tamper/expiry, SQLi parameterization, rollbacks |
| **Phase 15** | `tests/test_phase15_agent.py` | **11/11 PASS** | LangGraph 10 tools, multi-step workflow, HITL approvals (approve/reject/expiry/replay/rollback), security |
| **Phase 15** | `frontend/tests/agent.test.mjs` | **3/3 PASS** | Agent API client & `ADMIN`/`MANAGER` UI gating |
| **Phase 16** | `start_chancellor.bat` / `check_chancellor.bat` / `stop_chancellor.bat` | **PASS (4/4)** | Full local startup, health verification, clean shutdown (`ports_open=False`, `pids=False`) |
| **Phase 16** | Serialized GPU Concurrency (`LLM_MAX_CONCURRENT=1`) | **3/3 PASS** | `n=3` concurrent `/agent/run` completed in `8.331s` (`5,071 MiB` used / `2,825 MiB` free VRAM) |
| **Phase 16** | DB Backup & Restore Verification | **PASS** | `PRAGMA integrity_check=ok`, `foreign_key_check=0`, `23` products restored cleanly |
| **Phase 16** | Interactive Chromium Agent UI & Mobile E2E | **PASS** | Desktop `1280x800` (`AI Assistant`, `Live Inventory`, `STAFF` proposal/RBAC, `ADMIN` approve & reject) + Mobile `390x844` (0 console errors) |
| **Phase 16** | `npm.cmd run lint` & `npm.cmd run build` | **PASS** | 0 lint errors; production Vite bundle built cleanly |

## 2. Evidence Screenshots (`docs/final/screenshots/`)
- `01_staff_portal_sales_history.png`
- `02_mobile_responsive_e2e.png`
- `03_agent_assistant_mobile_verified.png`
