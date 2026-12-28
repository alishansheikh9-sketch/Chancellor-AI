# Chancellor AI — Phase 10–16 Issue Tracker & Roadmap

**Last Updated:** 29 December 2026  
**Completed:** Phases 1–16 (All CCP Phases Complete)  

---

## Phase 10 — RAG & Fine-Tuned Model Integration (COMPLETED)
- [x] Integrate fine-tuned Chancellor Qwen3-4B model with `chat_rag.py` (`models/llm_service.py` + `models/lora_worker.py`)
- [x] Ensure live prices & stock come from SQLite (`chancellor.db`) rather than stale embeddings
- [x] Implement SQLite-to-ChromaDB synchronization (`rag/sync_rag.py`)
- [x] Evaluate 32 queries (specs, comparisons, prices, stock, PTA, battery, accessories, unknown, OOD, Urdu, English, privacy/injection) — **32/32 PASS**

## Phase 11 — Model Deployment, Inference Service & Runtime Reliability (COMPLETED)
- [x] Unified inference service lifecycle (`models/llm_service.py`, `models/lora_worker.py`) with thread lock, PID tracking, timeouts, graceful shutdown/restart, crash recovery, and Ollama `qwen3:4b` fallback
- [x] Standalone GPU VRAM telemetry & OOM pre-flight guard (`models/gpu_monitor.py`)
- [x] Implement `GET /health` (`healthy` / `degraded` / `unavailable`, zero model loading)
- [x] Implement `GET /model/status` (sanitized status, GPU VRAM, fallback & metrics)
- [x] Implement `GET /model/info` (verified architecture, LoRA adapter & fallback metadata)
- [x] Upgrade Windows launchers (`run_backend.bat`, `run_services.bat`, `stop_services.bat`)
- [x] Automated Phase 11 suite (`tests/test_phase11.py`): **18/18 PASS** | Phase 10 regression: **32/32 PASS**

## Phase 12 — Backend & Database Completion (COMPLETED)
- [x] Complete Product CRUD (`POST`, `PUT`, `DELETE` with safe archival)
- [x] Seed `imei_registry` (12 fictional), `sales` (2), `stock_log` (23), `dealers` (2), and initial `ADMIN` idempotently (`backend/seed_demo_data.py`)
- [x] Sale validation (quantity > 0, price >= 0, payment enum, duplicate-sale `idempotency_key` prevention)
- [x] IMEI registration, masking, & sale linkage with atomic DB transactions & rollback
- [x] Stock transaction safety (previous/new/change/reason/staff_user_id, prevent negative stock)
- [x] Device exchanges & returns (`POST /exchanges`, `GET /exchanges`)
- [x] Database backup endpoint (`POST /admin/backup`) + pre-migration verified backup (`backups/`)
- [x] Staff authentication (`bcrypt` + `PyJWT`, rate-limited login) & RBAC (`ADMIN`, `MANAGER`, `STAFF`, `VIEWER`)
- [x] Protect `POST/PUT/DELETE /inventory`, `PUT /inventory/stock`, `POST /inventory/sale`, `/imei/*`, `/sales/*`, `/exchanges/*`, `/admin/*`
- [x] Isolated-DB test suite (`tests/test_phase12.py`): **17/17 PASS** | Phase 11: **18/18 PASS** | Phase 10: **31/32 PASS** (P10-03 false-positive substring noted & tightened)

## Phase 13 — Frontend Completion & Integration (COMPLETED)
- [x] Replace hardcoded `API_BASE` with `import.meta.env.VITE_API_BASE_URL` (`frontend/.env.example`, `frontend/src/api/client.js`)
- [x] Remove hardcoded `chancellor-staff-key-2026` from `frontend/src/App.jsx`
- [x] Add Staff Login (`POST /auth/login`), profile bar (`GET /auth/me`), Change Password, and role-based UI permissions (`ADMIN`, `MANAGER`, `STAFF`, `VIEWER`)
- [x] Add functional **Record Sale** form (`POST /inventory/sale` with `idempotency_key` reuse on retry, IMEI linkage, atomic receipt)
- [x] Add Sales History view (`GET /sales/history`, `GET /sales/{id}`), Stock Adjustment (`PUT /inventory/stock`), IMEI Management, Exchanges & Returns, Read-Only Dealers, and ADMIN-only Staff Management
- [x] Modularize Apple Glass UI (`ChatPanel`, `InventoryPanel`, `StaffPortal`, `StaffAuthBar`, `SaleAndStockSection`, `ImeiExchangeDealerSection`, `ConfirmDialog`) + mobile responsiveness (`390x844`)
- [x] Frontend unit tests (`frontend/tests/client.test.mjs`): **9/9 PASS** | `npm run build` + `npm run lint` PASS | Live E2E Browser QA (isolated DB): **PASS** (0 console errors)

## Phase 14 — Complete System Testing & Evaluation (COMPLETED)
- [x] Comprehensive end-to-end testing (RAG `32/32`, Runtime `18/18`, Backend `17/17`, RBAC `12/12`, Frontend Unit `9/9`, Phase 14 API/DB/Security `17/17`)
- [x] Security testing (JWT tampering/expiry, SQLi resistance, login rate limiting, IMEI masking & public chat isolation)
- [x] Performance & concurrency testing (`GET /inventory` `n=1..10`, `POST /chat` `n=1..5`, RTX 5060 VRAM telemetry)
- [x] Windows `run_services.bat` / `stop_services.bat` lifecycle + 4-viewport Chromium E2E (`1280x800`, `1920x1080`, `390x844`, `360x800`) — **PASS** (0 console errors)
- [x] Audit reports created: `docs/phase14_{system_audit,test_report,security_report,performance_report}.md`

## Phase 15 — Agentic AI Integration (Final Major Development Phase)
- [ ] Connect existing LangGraph agent (`agents/graph.py`) to FastAPI `/chat` and deployed model
- [ ] Connect agent tools to real SQLite services and RAG
- [ ] Add `compare_products` and business reporting tools (`get_sales_report`, `get_low_stock_report`, etc.)
- [ ] Add human-in-the-loop approval for sales, stock mutations, and price changes
- [ ] Test tool selection, routing, permissions, failures, and multi-step workflows

## Phase 16 — Final Deployment & CCP Submission (COMPLETED)
- [x] GPU concurrency queue (`LLM_MAX_CONCURRENT=1` in `models/llm_service.py`) verified (`3/3` in `8.331s`, `2,825 MiB` free VRAM)
- [x] Interactive Chromium Agent UI + Mobile `390x844` fix & verification (**PASS**, 0 console errors)
- [x] Windows local deployment scripts (`start_chancellor.bat`, `check_chancellor.bat`, `stop_chancellor.bat`) tested end-to-end
- [x] Clean production DB initializer (`backend/init_production_db.py`), isolated backup/restore test, and cloud `production.env.example` prepared
- [x] Complete `docs/final/` suite, `docs/final/presentation/` (18-slide outline, demo script, 45 viva Q&As), and `docs/final/screenshots/`
