# Chancellor AI — Final Academic CCP Project Report

**Project Title:** Chancellor AI: Intelligent Business Assistant & Agentic Operations System for Chancellor Electronics  
**Business Context:** Chancellor Electronics, Saddar Mobile Market, Karachi, Pakistan  
**Date:** December 2026  

---

## Abstract
**Chancellor AI** is an end-to-end, locally deployable AI business assistant built for mobile phone and electronics retail operations. Combining a **QLoRA fine-tuned Qwen3-4B** model, **Retrieval-Augmented Generation (RAG)** via ChromaDB and `all-MiniLM-L6-v2`, **live SQLite grounding**, a **FastAPI** backend with `bcrypt`/`JWT` Role-Based Access Control (RBAC), a **LangGraph Agentic AI** workflow engine with **Human-in-the-Loop (HITL) approvals**, and a **React 19 + Vite 8** Apple Glass web interface, the system automates customer inquiries and staff workflows while eliminating price/stock hallucinations and protecting sensitive IMEI and customer records.

---

## 1. Introduction & Problem Statement
Mobile retail shops in markets such as Saddar Mobile Market (Karachi) handle complex domain attributes—including **PTA-approved, Non-PTA, JV (Gevey), and CPID** statuses, used device **battery health** percentages, variant-specific pricing, and **15-digit IMEI** tracking. Existing manual workflows suffer from:
- Slow, repetitive customer inquiries across English and Roman Urdu.
- Generic LLMs hallucinating outdated prices, unavailable stock, or non-existent devices.
- Uncontrolled or error-prone manual stock, sale, and trade-in record keeping.

## 2. Objectives (Five Core CCP Requirements)

### Objective 1: Pretrained LLM Selection
- **Selected Model:** **Qwen3-4B** (`unsloth/Qwen3-4B-Instruct-2507-unsloth-bnb-4bit`, Ollama fallback `qwen3:4b`).
- **Justification:** Fits comfortably inside an **NVIDIA GeForce RTX 5060 (8 GB VRAM)** in 4-bit quantization (`~3.69 GB` PyTorch allocated), supports strong reasoning, tool-calling, and bilingual English/Roman Urdu comprehension locally with zero cloud API cost.

### Objective 2: RAG Implementation
- **Corpus:** 23 structured products (`dataset/products.csv`) with 14 domain fields.
- **Embeddings & Vector Store:** `all-MiniLM-L6-v2` (384-dim) + persistent **ChromaDB** (`./chroma_db`, cosine distance, threshold `0.60`, hybrid brand/budget/model rerank).
- **Live SQLite Grounding:** ChromaDB retrieves semantic candidates, while **SQLite (`chancellor.db`)** is queried live for authoritative prices and stock—preventing stale embeddings and hallucinated prices (`32/32` Phase 10 RAG evaluation PASS).

### Objective 3: Model Fine-Tuning (QLoRA)
- **Dataset:** Cleaned ChatML JSONL (`finetuning/dataset.jsonl`, split into train/validation) covering Chancellor Electronics identity, PTA/JV/CPID terminology, English/Roman Urdu, and refusal to invent prices/stock.
- **Training:** Executed via **Unsloth + QLoRA** (`r=16`, 4-bit NF4, `.venv-finetuning`, PyTorch `2.11.0+cu128` on RTX 5060), saving adapter weights to `finetuning/chancellor_lora/` and verifying fresh-process reload.

### Objective 4: Model Deployment
- **Unified Inference Service (`models/llm_service.py`):** Manages a persistent FastAPI LoRA worker (`models/lora_worker.py` on `127.0.0.1:11435`), GPU VRAM pre-flight monitoring (`models/gpu_monitor.py`), serialized GPU request queuing (`LLM_MAX_CONCURRENT=1`), crash recovery, and automatic fallback to **Ollama `qwen3:4b`** (`127.0.0.1:11434`).
- **Observability:** `GET /health`, `GET /model/status`, `GET /model/info`, plus Windows deployment scripts (`start_chancellor.bat`, `stop_chancellor.bat`, `check_chancellor.bat`).

### Objective 5: Agentic AI Integration
- **LangGraph (`agents/graph.py`, `agents/tools.py`):** Role-scoped `StateGraph` with **9 read-only tools** (including `compare_products`, `get_low_stock_report`, `get_inventory_summary`), **1 reporting tool** (`get_sales_report` for `ADMIN`/`MANAGER`), and **4 controlled write-proposal tools** (`propose_record_sale`, `propose_update_stock`, `propose_register_imei`, `propose_create_exchange`).
- **Human-in-the-Loop Approvals (`backend/services/approval_service.py`):** Sensitive actions pause as `needs_approval` (`30`-minute TTL, replay `409` protection, server-validated args only, atomic rollback) until approved or rejected by `ADMIN`/`MANAGER`.

---

## 3. Methodology, Architecture & Implementation
- **Backend:** FastAPI + SQLAlchemy + SQLite (`chancellor.db`) with `bcrypt` hashing, `PyJWT` (`HS256`) tokens, 4-role RBAC (`ADMIN`, `MANAGER`, `STAFF`, `VIEWER`), login rate limiting, atomic sales (`idempotency_key`), IMEI masking, exchanges, and audit logs.
- **Frontend:** React 19 + Vite 8 Apple Glass UI (`ChatPanel`, `InventoryPanel`, `StaffPortal`, `AgentAssistantSection`, `SaleAndStockSection`, `ImeiExchangeDealerSection`, native `<dialog>` `ConfirmDialog`).

## 4. Testing, Results & Limitations
- **Summary:** Phase 10 (`32/32`), Phase 11 (`18/18`), Phase 12 (`17/17` + `12/12` RBAC), Phase 13 (`9/9` unit + E2E), Phase 14 (`17/17` API/DB/security + 4-viewport E2E), Phase 15 (`11/11` Agent + `3/3` frontend unit), and Phase 16 local deployment & concurrency verification all **PASS** (see `docs/final/testing_and_results.md`).
- **Limitations:** Single-GPU serialization (`LLM_MAX_CONCURRENT=1`) limits high-concurrency LLM throughput; `sessionStorage` JWT carries XSS trade-offs vs `HttpOnly` cookies; full dealer purchase/payment CRUD is deferred (read-only `GET /admin/dealers`); cloud hosting is prepared (`production.env.example`) but not publicly hosted.

## 5. Conclusion
Chancellor AI fulfills all five CCP objectives in a cohesive, secure, locally deployable system ready for university demonstration and defense.

## 6. References
1. Yang, A., et al. (2025). *Qwen3 Technical Report*. Alibaba Group. https://arxiv.org/abs/2505.09388
2. Lewis, P., et al. (2020). *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks*. NeurIPS 2020. https://arxiv.org/abs/2005.11401
3. Hu, E. J., et al. (2021). *LoRA: Low-Rank Adaptation of Large Language Models*. ICLR 2022. https://arxiv.org/abs/2106.09685
4. Dettmers, T., et al. (2023). *QLoRA: Efficient Finetuning of Quantized LLMs*. NeurIPS 2023. https://arxiv.org/abs/2305.14314
5. Reimers, N., & Gurevych, I. (2019). *Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks*. EMNLP 2019. https://arxiv.org/abs/1908.10084
6. LangChain Inc. *LangGraph Documentation*. https://langchain-ai.github.io/langgraph/
7. Ramírez, S. *FastAPI Documentation*. https://fastapi.tiangolo.com/
8. Chroma. *ChromaDB Documentation*. https://docs.trychroma.com/
