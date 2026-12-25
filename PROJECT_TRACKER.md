# Chancellor AI — Phase 10–16 Issue Tracker & Roadmap

**Last Updated:** 25 December 2026  
**Completed:** Phases 1–10  

---

## Phase 10 — RAG & Fine-Tuned Model Integration (COMPLETED)
- [x] Integrate fine-tuned Chancellor Qwen3-4B model with `chat_rag.py` (`models/llm_service.py` + `models/lora_worker.py`)
- [x] Ensure live prices & stock come from SQLite (`chancellor.db`) rather than stale embeddings
- [x] Implement SQLite-to-ChromaDB synchronization (`rag/sync_rag.py`)
- [x] Evaluate 32 queries (specs, comparisons, prices, stock, PTA, battery, accessories, unknown, OOD, Urdu, English, privacy/injection) — **32/32 PASS**

## Phase 11 — Model Deployment
- [ ] Create unified inference service (export GGUF + `ollama create chancellor-qwen3:4b` or dedicated HF/Unsloth loader)
- [ ] Implement `GET /health`
- [ ] Implement `GET /model/status`
- [ ] Implement `GET /model/info`
- [ ] Configure timeout, model loading error handling, and `.env` settings

## Phase 12 — Backend & Database Completion
- [ ] Complete Product CRUD (`POST`, `PUT`, `DELETE`)
- [ ] Seed `imei_registry`, `sales`, and `stock_log` idempotently
- [ ] Sale validation (quantity > 0, price >= 0, duplicate sale prevention)
- [ ] IMEI registration & sale linkage with atomic DB transactions & rollback
- [ ] Stock transaction safety (prevent negative stock)
- [ ] Database backup utility/endpoint
- [ ] Staff authentication (hashed passwords / JWT or secure token) & role-based permissions
- [ ] Protect `PUT /inventory/stock`, `POST /inventory/sale`, `POST /imei/check`

## Phase 13 — Frontend Completion & Integration
- [ ] Replace hardcoded `API_BASE` with `import.meta.env.VITE_API_BASE_URL`
- [ ] Remove hardcoded `chancellor-staff-key-2026` from `frontend/src/App.jsx`
- [ ] Add Staff Login & role-based UI permissions
- [ ] Add functional **Record Sale** form (product, IMEI, price, customer, payment method)
- [ ] Add Sales history view

## Phase 14 — Complete System Testing & Evaluation (Gate Before Phase 15)
- [ ] Comprehensive end-to-end testing (LLM, RAG, Backend, Frontend, Deployment)
- [ ] Security testing (auth, unauthorized access, IMEI isolation in public chat)
- [ ] Performance & latency testing + regression suite
- [ ] Resolve all critical/major bugs before Agentic AI integration

## Phase 15 — Agentic AI Integration (Final Major Development Phase)
- [ ] Connect existing LangGraph agent (`agents/graph.py`) to FastAPI `/chat` and deployed model
- [ ] Connect agent tools to real SQLite services and RAG
- [ ] Add `compare_products` and business reporting tools (`get_sales_report`, `get_low_stock_report`, etc.)
- [ ] Add human-in-the-loop approval for sales, stock mutations, and price changes
- [ ] Test tool selection, routing, permissions, failures, and multi-step workflows

## Phase 16 — Final Deployment & CCP Submission
- [ ] Final production deployment config & verification
- [ ] Update `README.md`, installation/user manuals, architecture diagrams
- [ ] Capture application screenshots
- [ ] Final CCP academic report, presentation slides, demo script, and viva Q&A
