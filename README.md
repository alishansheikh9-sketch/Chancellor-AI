# CHANCELLOR ELECTRONICS — AI Business Assistant (Chancellor AI)
**Project Roadmap & Progress Report**  
**Status Date:** 29 December 2026  
**Current Phase:** Phase 16 Completed (Final Verification, Local Deployment, Cloud Prep & CCP Submission Ready)

---

## 1. Project Overview
**Chancellor AI** is an AI-powered business assistant designed specifically for **Chancellor Electronics**, a retail and wholesale mobile and electronics shop located in **Saddar Mobile Market, Karachi, Pakistan**.

The assistant answers customer and staff queries regarding product availability, specifications, condition, PTA status, and live pricing using shop-grounded data. Later phases will expand into inventory management, sales tracking, dealer ledgers, and staff workflows via FastAPI, LangGraph agents, and a React frontend.

### Academic Project Scope
- Pretrained local LLM (Qwen3-4B via Ollama).
- Retrieval-Augmented Generation (RAG) using ChromaDB and Sentence Transformers.
- Shop-specific fine-tuning (LoRA/QLoRA with Unsloth).
- Structured business database (SQL Server / PostgreSQL / SQLite) with FastAPI backend.
- Agentic AI workflow orchestration with LangGraph.
- Shop management web interface with React.

---

## 2. Technology Stack

| Layer | Component / Tool | Version / Details | Status |
| :--- | :--- | :--- | :--- |
| **IDE / Editor** | Visual Studio Code | Latest with Python extension | Active |
| **Language** | Python | 3.11.9 (64-bit) | Active |
| **Local LLM Runner** | Ollama | `ollama.exe` (v0.40+) | Active |
| **Base LLM** | Qwen3-4B | Ollama tag: `qwen3:4b` | Active |
| **Embedding Model** | Sentence Transformers | `all-MiniLM-L6-v2` (384-dim) | Active |
| **Vector Database** | ChromaDB | Persistent Client (`./chroma_db`) with Cosine distance | Active |
| **Console UI** | Rich & ANSI Escape Sequences | UTF-8, ANSI bold formatting (`\033[1m`) | Active |
| **Evaluation Engine** | Automated Benchmark Harness | `rag/evaluate_rag.py` | Active |
| **Backend API** | FastAPI + Uvicorn | REST API (`backend/main.py`) | Active |
| **Business Database** | SQLite + SQLAlchemy | `chancellor.db` (23 products seeded; SQL Server-ready via `DATABASE_URL`) | Active |
| **Agentic AI** | LangGraph + LangChain | 6 tools + StateGraph (`agents/graph.py`) | Built (Phase 15 integration) |
| **Frontend UI** | React 19 + Vite 8 | Apple Glass SPA (`frontend/src/App.jsx`) | Active |
| **Fine-Tuning** | Unsloth + QLoRA (`.venv-finetuning`) | `unsloth/Qwen3-4B-Instruct-2507-unsloth-bnb-4bit` (`r=16`, `cu128` on RTX 5060) | Completed (`chancellor_lora/`) |

---

## 3. Work Completed to Date

### Initial Setup & Proof of Concept
- Installed Python 3.11.9, VS Code, and Ollama.
- Pulled and verified the `qwen3:4b` model locally.
- Created the project folder structure and initial sample dataset.

### Phase 1 — RAG Reliability & Prototype Hardening (COMPLETED)
- **True Semantic Search**: Replaced brittle substring checking with genuine vector retrieval via `all-MiniLM-L6-v2`.
- **Cosine Metric in ChromaDB**: Configured `hnsw:space: cosine` for standardized distance evaluation.
- **Structured Metadata Indexing**: Embedded product attributes (`brand`, `model`, `category`, `variant`, `price`, `stock`).
- **Clean Terminal UI**: ANSI bold formatting (`\033[1m...\033[0m`) with zero raw asterisks (`**`) and zero bracketed tags.
- **Windows UTF-8 & Offline Resiliency**: Fixed `cp1252` encoding errors and added `HF_HUB_OFFLINE=1` configuration.

### Phase 2 — Business Data Expansion (COMPLETED)
- **Expanded Real-World Schema**: Added 14 comprehensive fields reflecting the authentic Karachi Saddar Mobile Market:
  - `product_id`, `category`, `brand`, `model`, `variant`, `color`, `condition`, `battery_health`, `pta_status`, `warranty`, `box_accessories`, `price`, `stock`, `notes`.
- **Comprehensive 23-Product Inventory (`dataset/products.csv`)**:
  - Covered New and Used iPhones (82%–100% Battery), PTA/JV/Non-PTA statuses, Samsung Galaxy series, Google Pixel, Earbuds, Smartwatches, and Fast Chargers.
  - Included items with `stock: 0` (iPhone 15 Plus, Galaxy S22) to test out-of-stock signaling.
- **Vector Database Ingestion**: Rebuilt ChromaDB collection (`./chroma_db`) with rich multi-line representations and structured numeric metadata.

### Phase 16 — Final Verification, Local Deployment & CCP Submission (COMPLETED)
- **Windows Demo Launchers**: `start_chancellor.bat`, `check_chancellor.bat` (`scripts/check_chancellor.py`), and `stop_chancellor.bat` verified end-to-end.
- **GPU Concurrency Guard**: Added `LLM_MAX_CONCURRENT=1` semaphore in `models/llm_service.py` (`3/3` concurrent Agent requests in `8.331s`, `2,825 MiB` free VRAM).
- **Interactive UI & Mobile Fix**: Verified `AI Assistant`, `Live Inventory`, `STAFF`/`ADMIN` Agent approvals & rejections, and Mobile `390x844` layout in Chromium (`0` console errors).
- **Production Prep & Final Docs**: `production.env.example`, `backend/init_production_db.py`, [`docs/final/final_project_report.md`](docs/final/final_project_report.md), [`docs/final/phase16_final_report.md`](docs/final/phase16_final_report.md), and [`docs/final/presentation/`](docs/final/presentation/presentation_outline.md).

### Phase 15 — LangGraph Agentic AI Integration, Agent API & Approvals (COMPLETED)
- **FastAPI Agent API (`backend/routes/agent.py`, `backend/services/agent_service.py`)**: `POST /agent/run`, `GET /agent/status`, `GET /agent/executions`, and `/agent/approvals/*` (`create`, `list`, `get`, `approve`, `reject`) with JWT RBAC, idempotency deduplication, timeouts, max iterations, and SQL/IMEI guards.
- **LangGraph + Live Tools (`agents/graph.py`, `agents/tools.py`)**: Reuses `models/llm_service.py` (LoRA `:11435` + Ollama `qwen3:4b` fallback), 9 read-only tools, `get_sales_report` (`ADMIN`/`MANAGER`), and 4 human-approval write-proposal tools (`propose_record_sale`, `propose_update_stock`, `propose_register_imei`, `propose_create_exchange`).
- **Frontend Agent Assistant (`frontend/src/components/AgentAssistantSection.jsx`)**: Dedicated Staff Portal Agent tab with tool activity trace, execution history, and `ADMIN`/`MANAGER` Approve/Reject modal controls.
- **Verification**: `tests/test_phase15_agent.py` **11/11 PASS** | `frontend/tests/agent.test.mjs` **3/3 PASS** | `npm run lint` & `npm run build` **PASS** | Live HTTP E2E **PASS**. Reports: [`docs/phase15_agent_architecture.md`](docs/phase15_agent_architecture.md), [`docs/phase15_agent_api.md`](docs/phase15_agent_api.md), [`docs/phase15_approval_workflow.md`](docs/phase15_approval_workflow.md), [`docs/phase15_security_report.md`](docs/phase15_security_report.md), [`docs/phase15_test_report.md`](docs/phase15_test_report.md), [`docs/phase15_performance_report.md`](docs/phase15_performance_report.md).

### Phase 14 — Complete System Audit, Testing, Security & Performance (COMPLETED)
- **Full-Stack Verification**:
  - `rag/test_phase10.py`: **32/32 PASS** (plus live SQLite override, ChromaDB incremental sync, and Ollama fallback)
  - `tests/test_phase11.py`: **18/18 PASS** | `tests/test_phase12.py`: **17/17 PASS** | `tests/test_phase12_rbac_spotcheck.py`: **12/12 PASS**
  - `tests/test_phase14_comprehensive.py`: **17/17 PASS** (API endpoints, DB integrity/rollbacks, JWT tampering/expiry, SQLi parameterization, rate limiting)
  - `frontend/tests/client.test.mjs`: **9/9 PASS** | `npm run lint` (0 errors) | `npm run build` PASS
  - **Windows Lifecycle & 4-Viewport E2E**: Verified `run_services.bat` → Chromium E2E (`1280x800`, `1920x1080`, `390x844`, `360x800`, 0 console errors) → `stop_services.bat` (0 orphan listeners, 0 stale PID files).
- **Reports**: [`docs/phase14_system_audit.md`](docs/phase14_system_audit.md), [`docs/phase14_test_report.md`](docs/phase14_test_report.md), [`docs/phase14_security_report.md`](docs/phase14_security_report.md), [`docs/phase14_performance_report.md`](docs/phase14_performance_report.md).

### Phase 13 — Frontend Completion & Backend Integration (COMPLETED)
- **Centralized API Client (`frontend/src/api/client.js`, `frontend/.env.example`)**: Reads `VITE_API_BASE_URL`, attaches `Authorization: Bearer <token>` from `sessionStorage`, normalizes `401`/`403`/`404`/`422`/`429`/`500` and network errors, and clears expired sessions automatically. Removed hardcoded `API_BASE` and static `chancellor-staff-key-2026`.
- **Modular Apple Glass Interface**:
  - `ChatPanel.jsx`: RAG-grounded AI Customer Assistant (`POST /chat`) with Clear Chat, quick prompts, and Roman Urdu/English support.
  - `InventoryPanel.jsx`: Live inventory (`GET /inventory`), brand/category/stock filtering, detail modal (`GET /inventory/{id}`), and `ADMIN`/`MANAGER` Product CRUD with native `<dialog>` confirmation.
  - `StaffAuthBar.jsx` & `StaffPortal.jsx`: JWT login, password visibility toggle, Change Password modal, and role-based subtabs (`ADMIN`, `MANAGER`, `STAFF`, `VIEWER`).
  - `SaleAndStockSection.jsx`: Atomic **Record Sale** (`POST /inventory/sale` with `idempotency_key` reuse on retry), **Stock Adjustment** (`PUT /inventory/stock`), and **Sales History**.
  - `ImeiExchangeDealerSection.jsx`: **IMEI Management** (respecting backend masking), **Exchanges & Returns**, **Dealers (Read-Only)**, and `ADMIN`-only **Staff Management**.
- **Verification**: `npm run lint` (0 errors), `npm run build` PASS, `node --test frontend/tests/client.test.mjs` **9/9 PASS**, and live Chromium E2E QA (Desktop `1280x800` & Mobile `390x844`) **PASS** with 0 console errors. See [`docs/phase13_report.md`](docs/phase13_report.md).

### Phase 12 — Backend, Database, Auth/RBAC & Security (COMPLETED)
- **Previous-Phase Regression Audit (`docs/previous_phase_regression_report.md`)**: End-to-end verified `run_services.bat` → live `POST /chat` → `stop_services.bat` (0 orphan listeners, 0 stale PID files), RTX 5060 `sm_120` CUDA env, SQLite integrity, and Vite build.
- **Database Migration & Backup (`backend/migrations.py`, `backups/`)**: Safe idempotent schema migration adding `users`, `exchanges`, `audit_logs`, `dealers`, `dealer_purchases`, `dealer_payments`, plus stock/sales/IMEI tracking columns. Pre-migration backup verified.
- **Idempotent Demo Seeding (`backend/seed_demo_data.py`)**: 12 fictional IMEIs, 2 sales, 23 baseline `stock_log` entries, 2 Saddar dealers, and env-configured initial `ADMIN` user.
- **Authentication & RBAC (`backend/security.py`, `backend/routes/auth.py`)**: `bcrypt` password hashing, `PyJWT` access tokens with expiry, rate-limited `/auth/login`, `/auth/me`, `/auth/change-password`, ADMIN-only `/auth/register`, and roles `ADMIN`, `MANAGER`, `STAFF`, `VIEWER`.
- **Full Business API**:
  - Product CRUD (`GET/POST/PUT/DELETE /inventory`) with safe archival & ChromaDB sync
  - Transactional stock updates (`PUT /inventory/stock`) with `previous_stock`/`new_stock`/staff logging
  - Atomic sales (`POST /inventory/sale`) with `idempotency_key` duplicate prevention & IMEI sale linkage
  - Protected IMEI management (`/imei/register`, `/imei/check`, `/imei/history`, `/imei/{id}`) with role-based masking
  - Device exchanges/returns (`POST/GET /exchanges`) & sales history (`/sales`, `/sales/history`, `/sales/{id}`)
  - Admin endpoints (`/admin/audit-logs`, `/admin/backup`, `/admin/dealers`)
- **Verification**: `tests/test_phase12.py` **17/17 PASS** | `tests/test_phase11.py` **18/18 PASS** | `rag/test_phase10.py` **31/32 PASS** (P10-03 answered accurately that iPhone 15 Plus is out of stock; strict `"2 units"` substring flagged a valid iPhone 15 Pro Max mention — matcher tightened).

### Phase 11 — Model Deployment, Inference Service & Runtime Reliability (COMPLETED)
- **Observability Endpoints (`backend/routes/system.py`)**:
  - `GET /health` — Lightweight check of SQLite & ChromaDB (`healthy` / `degraded` / `unavailable`); never loads LLM weights.
  - `GET /model/status` — Active backend/model, LoRA worker readiness, Ollama status, GPU VRAM telemetry, fallback state, and inference metrics (no secrets/private paths).
  - `GET /model/info` — Verified model architecture (`Qwen3ForCausalLM`), LoRA adapter config (`r=16`, `alpha=16`), 4-bit NF4 quantization, and fallback model info.
- **Hardened Worker Lifecycle (`models/llm_service.py`, `models/lora_worker.py`)**:
  - Thread-locked single-worker startup, PID reuse (`models/.lora_worker.pid`), `POST /shutdown`, graceful restart, payload validation, startup/inference timeouts, crash recovery, and safe Ollama fallback.
- **GPU Monitoring (`models/gpu_monitor.py`)**: Standalone `nvidia-smi` telemetry + VRAM pre-flight guard + HTTP 507 CUDA OOM handling (never kills unrelated GPU processes).
- **Windows Startup / Shutdown Order**:
  1. `run_services.bat` — verifies/starts Ollama (`:11434`), pre-warms LoRA worker (`:11435`), waits for readiness, and launches FastAPI (`:8000`).
  2. `run_frontend.bat` — launches React/Vite (`:5173`).
  3. `stop_services.bat` — gracefully stops LoRA worker (`:11435`) and FastAPI (`:8000`), leaving Ollama untouched.
- **Troubleshooting**: If `/model/status` shows `fallback_active: true`, check free VRAM (`gpu.free_mb`) against `MIN_FREE_VRAM_MB` (default `3500`), verify `.venv-finetuning` exists, or inspect `metrics.last_error`.
- **Verification**: `tests/test_phase11.py` **18/18 PASS** | `rag/test_phase10.py` regression **32/32 PASS**.

### Phase 10 — RAG & Fine-Tuned Model Integration (COMPLETED)
- **Unified Model Service (`models/llm_service.py`, `models/lora_worker.py`)**: Serves the Phase 9 fine-tuned `chancellor-qwen3-4b-lora` adapter (`4.03 GB` VRAM on RTX 5060) with automatic fallback to Ollama `qwen3:4b`.
- **Live SQLite Grounding (`chat_rag.py`)**: Hybrid ChromaDB retrieval (`all-MiniLM-L6-v2` + Urdu-script normalization + budget/brand/model reranking) followed by live SQLite `Product` lookup so prices and stock are never read from stale embeddings.
- **SQLite-to-ChromaDB Sync (`rag/sync_rag.py`)**: Supports incremental upsert/delete (`python rag/sync_rag.py`) and full rebuild (`python rag/sync_rag.py --rebuild`).
- **Privacy & Prompt-Injection Guardrails**: Server-side blocking of IMEI, customer info, and prompt-injection requests in public chat; plain-text JSON output on `POST /chat` (zero ANSI codes).
- **32-Query Verification (`rag/test_phase10.py`, `rag/phase10_evaluation_report.md`)**: **32/32 (100%)** benchmark pass rate, live DB override pass, incremental sync pass, `POST /chat` + Ollama fallback pass.

### Phase 7 — React Frontend Application (COMPLETED)
- **Vite + React SPA (`frontend/`)**: Modern dashboard built with semantic accessibility and real-time backend integration.
- **AI Customer Assistant**: Real-time chat connecting to `POST /chat` with quick-prompt chips for instant queries.
- **Live Inventory Explorer**: Dynamic table connecting to `GET /inventory` with multi-factor filtering (Brand, Category, In-Stock, and search query).
- **Staff Portal & Restricted IMEI**: Authenticated IMEI status lookup (`POST /imei/check`) with API Key security barrier and real-time stock adjustment (`PUT /inventory/stock`).
- **Production Build**: Verified with `npm run build` (0 errors).

### Phase 6 — LangGraph Agentic Workflow (COMPLETED)
- **6 Real-Time Tools (`agents/tools.py`)**:
  - `search_inventory` — query SQLite DB by brand / category / price range / stock
  - `get_product` — full product details by ID
  - `check_stock` — real-time stock count
  - `rag_search` — semantic ChromaDB search for natural language queries
  - `list_out_of_stock` — all currently unavailable items
  - `get_all_brands` — brands stocked at Chancellor Electronics
- **LangGraph StateGraph (`agents/graph.py`)**:
  - AgentState → agent_node (Qwen3-4B decides) → tool_node (executes tools) → loops back → END
  - Conditional routing: tool call or final answer
- **Agentic CLI (`agents/run_agent.py`)**: Interactive terminal with real-time tool calls.
- **All tool tests passed**: DB search, product detail, stock check, OOS list verified.
- **Run**: `python agents/run_agent.py` (requires Ollama running)

### Phase 5 — FastAPI + SQL Backend (COMPLETED)
- **SQLAlchemy ORM Models (`backend/models.py`)**: Tables for `products`, `stock_log`, `sales`, `imei_registry`.
- **FastAPI Application (`backend/main.py`)**: Full REST API with CORS for React frontend.
- **Routes**:
  - `POST /chat` — customer query answered by Chancellor AI (RAG + Qwen3-4B)
  - `GET /inventory` — list all products (filterable by brand, category, in_stock)
  - `GET /inventory/{id}` — single product detail
  - `PUT /inventory/stock` — update stock count (staff use)
  - `POST /inventory/sale` — record a sale transaction with auto stock deduction
  - `POST /imei/check` — IMEI lookup (staff only, requires `X-API-Key` header)
- **SQLite Database (`chancellor.db`)**: Seeded with all 23 products from `products.csv`. Swap `DATABASE_URL` env var for SQL Server in production.
- **DB Tests**: 23/23 products seeded, 21 in-stock, 2 out-of-stock, all filters verified.
- **Run**: `uvicorn backend.main:app --reload --port 8000`
- **Docs**: `http://localhost:8000/docs` (Swagger UI)

### Phase 4 — Fine-Tuning Data & Training Pipeline (COMPLETED)
- **60-Example Instruction Dataset (`finetuning/dataset.jsonl`)**:
  - ChatML format, covering bilingual Urdu/English queries, PTA/JV/CPID explanations, out-of-stock handling, hallucination refusal, out-of-domain rejection, budget-based recommendations, and product comparisons.
- **Unsloth QLoRA Training Script (`finetuning/train.py`)**:
  - Base: `Qwen/Qwen2.5-3B-Instruct` | LoRA r=16, alpha=32 | 4-bit quantization | 3 epochs.
  - Target modules: `q_proj`, `k_proj`, `v_proj`, `o_proj`, `gate_proj`, `up_proj`, `down_proj`.
  - Output: `finetuning/chancellor_lora/` LoRA adapter weights.
- **RAG Boundary Maintained**: Prices, stock, and IMEI data are never baked into model weights. Fine-tuning trains *how the model talks*, not *what it knows*.

### Phase 3 — RAG Evaluation & Optimization (COMPLETED)
- **Constructed 15-Case Benchmark Matrix (`rag/eval_dataset.json`)**:
  - Direct price queries, battery health inquiries, PTA/JV/CPID status, budget filtering, zero-stock scenarios, anti-hallucination tests, and out-of-domain queries.
- **Automated Evaluation Engine (`rag/evaluate_rag.py`)**:
  - Built an automated testing and reporting engine with quantitative recall, accuracy, and latency tracking.
- **Optimal Parameter Calibration**:
  - Calibrated `RELEVANCE_THRESHOLD = 0.60` (valid queries fall at $0.27 \le \text{dist} \le 0.52$, while off-domain queries fall at $\text{dist} \ge 0.64$).
  - Set context window $K=4$ for comprehensive multi-product comparisons.
- **TC06 Fix — S24 Ultra vs S23 Ultra Disambiguation**:
  - Root cause: "S24" and "S23" produced nearly identical embeddings. Fixed by adding explicit `Brand:` and `Model:` lines in `build_rag.py` document format and rebuilding ChromaDB.
- **Output Formatting Fix — Zero Tag Leakage**:
  - `format_for_terminal()` now applied inside `ask_chancellor_ai()`. All callers receive clean ANSI output with no `[bold]`, `**`, or `<think>` leakage regardless of code path.
- **Final Verified Benchmark Results ([`rag/evaluation_report.md`](file:///c:/Users/alishan/Desktop/Chancellor%20AI/rag/evaluation_report.md))**:
  - **Retrieval Recall@4**: **100.0%** (13/13 targeted items retrieved).
  - **Retrieval Top-1 Hit Rate**: **92.3%** (12/13 target items at Rank 1).
  - **Factual Generation Accuracy**: **100.0%** (15/15).
  - **Overall Benchmark Accuracy**: **100.0%** (15/15 passed) ✅
  - **Mean Inference Latency**: ~13.47 seconds.

---

## 4. Current Project Structure

```text
Chancellor-AI/
├── README.md                 # Master project handover, documentation & progress report
├── main.py                   # Initial entrypoint banner
├── chat_rag.py               # Interactive RAG CLI assistant (Phase 1, 2, 3 calibrated)
├── read_products.py          # Formatted CSV inventory inspector
├── test_ai.py                # Ollama Qwen3 connectivity test
│
├── dataset/
│   └── products.csv          # 23-product realistic Saddar mobile shop inventory
│
├── rag/
│   ├── build_rag.py          # Embeds CSV records into ChromaDB with cosine metric & rich metadata
│   ├── search_rag.py         # Vector similarity search test module with distance inspection
│   ├── test_chat_rag.py      # Quick 6-scenario evaluation test suite
│   ├── eval_dataset.json     # Ground-truth 15-case benchmark dataset
│   ├── evaluate_rag.py       # Automated benchmark evaluation engine
│   └── evaluation_report.md  # Generated Phase 3 performance & accuracy report
│
├── chroma_db/                # Persistent ChromaDB vector database storage (23 embedded items)
│
├── .env.example              # Environment configuration template
├── .gitignore                # Git ignore rules
├── requirements.txt          # Core Python runtime dependencies
├── chancellor.db             # SQLite business database (23 products seeded)
├── run_backend.bat           # FastAPI Windows launcher
├── run_frontend.bat          # React/Vite Windows launcher
│
├── backend/                  # FastAPI REST backend (Phase 5)
│   ├── main.py               # FastAPI app entry point & CORS
│   ├── database.py           # SQLAlchemy engine & session dependency
│   ├── models.py             # Product, StockLog, Sale, IMEIRegistry ORM models
│   ├── schemas.py            # Pydantic request/response schemas
│   ├── seed_db.py            # Initial CSV-to-SQLite seeder
│   ├── requirements_backend.txt
│   └── routes/               # API routers (chat.py, inventory.py, imei.py)
│
├── frontend/                 # React + Vite Apple Glass SPA (Phase 7)
│   ├── package.json
│   ├── vite.config.js        # Dev server + /api proxy
│   ├── index.html
│   └── src/
│       ├── App.jsx           # AI Customer Assistant, Live Inventory, Staff Portal
│       └── index.css         # Apple Glassmorphism UI styling
│
├── agents/                   # LangGraph Agentic AI (Phase 6; Phase 15 integration)
│   ├── graph.py              # StateGraph (agent -> tools -> agent -> END)
│   ├── tools.py              # 6 database & RAG tools
│   ├── run_agent.py          # Interactive agent CLI
│   └── requirements_agents.txt
│
├── database/                 # Reserved for SQL migrations / backup scripts
├── models/                   # Reserved for local model / Modelfile configs
├── finetuning/               # Fine-tuning dataset & Unsloth QLoRA script (Phase 9)
│   ├── dataset.jsonl         # 60-example bilingual ChatML dataset
│   ├── train.py              # Unsloth QLoRA training pipeline (needs alignment to Qwen3-4B)
│   └── requirements_finetuning.txt  # GPU training dependencies
```

---

## 5. Current Inventory Dataset (`dataset/products.csv`)

| ID | Brand & Model | Variant & Color | Condition & Battery | PTA Status | Warranty | Price (PKR) | Stock |
| :---: | :--- | :--- | :--- | :--- | :--- | :---: | :---: |
| 1 | Apple iPhone 15 Pro Max | 256GB - Natural Titanium | New (Box Pack) / 100% | PTA Approved | 1 Year Apple Official | Rs. 445,000 | 2 |
| 2 | Apple iPhone 15 | 128GB - Black | New (Box Pack) / 100% | PTA Approved | 1 Year Apple Official | Rs. 250,000 | 3 |
| 3 | Apple iPhone 14 Pro | 128GB - Deep Purple | Used (10/10) / 89% | PTA Approved | 7 Days Check | Rs. 265,000 | 1 |
| 4 | Apple iPhone 13 | 128GB - Midnight | Used (9.5/10) / 85% | Non-PTA | 7 Days Check | Rs. 115,000 | 4 |
| 5 | Apple iPhone 13 | 128GB - Starlight | Used (9/10) / 82% | JV (Gevey) | 7 Days Check | Rs. 88,000 | 2 |
| 6 | Apple iPhone 11 | 64GB - White | Used (9/10) / 84% | PTA Approved | 7 Days Check | Rs. 72,000 | 3 |
| 7 | Apple iPhone 15 Plus | 256GB - Blue | New (Box Pack) / 100% | PTA Approved | 1 Year Apple Official | Rs. 280,000 | 0 |
| 8 | Samsung Galaxy S24 Ultra | 12GB 512GB - Titanium Black | New (Box Pack) | PTA Approved | 1 Year Samsung Official | Rs. 385,000 | 2 |
| 9 | Samsung Galaxy S23 Ultra | 12GB 256GB - Phantom Black | Used (10/10) | CPID Approved | 7 Days Check | Rs. 195,000 | 1 |
| 10 | Samsung Galaxy A55 | 8GB 256GB - Awesome Iceblue | New (Box Pack) | PTA Approved | 1 Year Samsung Official | Rs. 120,000 | 5 |
| 11 | Samsung Galaxy A15 | 6GB 128GB - Blue Black | New (Box Pack) | PTA Approved | 1 Year Samsung Official | Rs. 46,000 | 8 |
| 12 | Samsung Galaxy S22 | 8GB 128GB - Green | Used (9/10) | CPID Approved | 7 Days Check | Rs. 85,000 | 0 |
| 13 | Google Pixel 8 Pro | 12GB 128GB - Obsidian | Used (10/10) | CPID Approved | 7 Days Check | Rs. 155,000 | 2 |
| 14 | Google Pixel 7 | 8GB 128GB - Lemongrass | Used (9.5/10) | Non-PTA | 7 Days Check | Rs. 78,000 | 3 |
| 15 | Xiaomi Redmi Note 13 | 8GB 256GB - Midnight Black | New (Box Pack) | PTA Approved | 1 Year Official | Rs. 52,000 | 6 |
| 16 | Apple AirPods Pro (2nd Gen) | USB-C Type - White | New (Box Pack) | N/A | 1 Year Apple Official | Rs. 62,000 | 4 |
| 17 | Redmi Buds 6 Active | Standard - Black | New (Box Pack) | N/A | 6 Months Official | Rs. 4,500 | 12 |
| 18 | Samsung Galaxy Buds 2 Pro | Hi-Fi Audio - Graphite | New (Box Pack) | N/A | 6 Months Official | Rs. 28,000 | 3 |
| 19 | Samsung Galaxy Watch 6 | 44mm Bluetooth - Graphite | New (Box Pack) | N/A | 1 Year Official | Rs. 48,000 | 2 |
| 20 | Apple Watch Series 9 | 45mm GPS - Midnight | Used (10/10) / 98% | N/A | 7 Days Check | Rs. 98,000 | 1 |
| 21 | Samsung 25W Type-C Adapter | 25W PD 3.0 - Black | New (Box Pack) | N/A | 6 Months Warranty | Rs. 3,500 | 15 |
| 22 | Apple 20W USB-C Adapter | 20W PD - White | New (Box Pack) | N/A | 6 Months Warranty | Rs. 5,200 | 10 |
| 23 | Anker 313 Power Bank | 10000mAh 12W - Black | New (Box Pack) | N/A | 18 Months Official | Rs. 6,800 | 7 |

---

## 6. How to Run

### Run Benchmark Evaluation (Phase 3 Engine)
```powershell
python rag/evaluate_rag.py
```

### Run Interactive RAG Assistant (Phase 1-3)
```powershell
python chat_rag.py
```

### Run LangGraph Multi-Tool Agent (Phase 6)
```powershell
python agents/run_agent.py
```

### Run FastAPI REST Backend (Phase 5)
```powershell
uvicorn backend.main:app --reload --port 8000
```
- Swagger UI Documentation: `http://localhost:8000/docs`

### Run React Frontend Dashboard (Phase 7)
```powershell
cd frontend
npm run dev
```
- Web Application: `http://localhost:5173`

---

## 7. Sprint Roadmap & Progress Tracking

| Sprint | Phase | Goal / Target | Status |
| :---: | :---: | :--- | :---: |
| **Sprint 1** | **Phase 1** | **RAG reliability, cosine threshold, anti-hallucination, clean CLI** | **COMPLETED** |
| **Sprint 2** | **Phase 2** | **Expand product dataset with Saddar market fields (Battery %, PTA/JV, Condition)** | **COMPLETED** |
| **Sprint 3** | **Phase 3** | **RAG evaluation framework, test matrices, retrieval parameter tuning** | **COMPLETED** |
| **Sprint 4** | **Phase 4** | **Fine-tuning data curation, shop style adaptation, LoRA/QLoRA experiment** | **COMPLETED** |
| **Sprint 5** | **Phase 5** | **SQL Server schema (products, stock, sales, IMEI), FastAPI REST backend** | **COMPLETED** |
| **Sprint 6** | **Phase 6** | **LangGraph Agentic workflow (tool calling for stock, prices, ledger)** | **COMPLETED** |
| **Sprint 7** | **Phase 7** | **React frontend (chat interface, staff inventory dashboard)** | **COMPLETED** |
| **Sprint 8** | **Phase 8** | **System integration, security/IMEI privacy, final academic report & demo** | **READY TO START** |

---

## 8. Exact Starting Point for Next Session (Phase 8)

### Target: Phase 8 — System Integration, Final Verification & Demo Package
1. **End-to-End System Smoke Test**:
   - Verify simultaneous operation of Ollama (`qwen3:4b`), FastAPI Backend (`backend.main:app`), and React Frontend (`vite dev`).
2. **IMEI Data Isolation Audit**:
   - Formal check confirming zero leakage of IMEI data into vector embeddings or customer-facing LLM chat.
3. **Project Presentation & Final Academic Report**:
   - Deliverable summary covering all 8 phases of Chancellor AI.

---
*End of Progress Report — Updated 28 November 2026*
