# Chancellor AI — Presentation Outline (18 Slides)

1. **Title Slide:** Chancellor AI — Intelligent Business Assistant & Agentic Operations System (Chancellor Electronics, Saddar Karachi).
2. **Problem Statement:** Manual mobile retail challenges (PTA/JV/CPID, battery health, IMEI privacy, LLM price hallucinations).
3. **Project Objectives:** All 5 CCP pillars — LLM selection, RAG, QLoRA fine-tuning, deployment, Agentic AI.
4. **Existing System Limitations:** Generic chatbots invent prices, lack live DB grounding, and cannot safely execute workflows.
5. **Proposed System:** Integrated React + FastAPI + SQLite + ChromaDB + Qwen3-4B LoRA + LangGraph + HITL Approvals.
6. **System Architecture:** High-level diagram connecting Frontend, FastAPI, RAG, SQLite, LoRA Worker, Ollama, and LangGraph.
7. **Technology Stack:** Python 3.11.9, FastAPI, SQLAlchemy, SQLite, ChromaDB, Unsloth, Qwen3-4B, LangGraph, React 19, Vite 8.
8. **LLM Selection:** Why Qwen3-4B fits RTX 5060 8 GB VRAM with bilingual English/Roman Urdu support.
9. **RAG Pipeline:** `all-MiniLM-L6-v2` + ChromaDB cosine search + live SQLite price/stock grounding (`32/32` PASS).
10. **QLoRA Fine-Tuning:** 4-bit NF4, `r=16`, ChatML dataset, domain tone without memorizing volatile prices.
11. **Model Deployment:** Persistent LoRA worker (`:11435`), serialized GPU queue (`LLM_MAX_CONCURRENT=1`), Ollama fallback (`:11434`), `/health` & `/model/status`.
12. **Agentic AI (LangGraph):** 10 read/report tools + 4 controlled write-proposal tools (`propose_*`) + `StateGraph` loop bounds.
13. **Human-in-the-Loop & Security:** `bcrypt` + `PyJWT` RBAC (`ADMIN`/`MANAGER`/`STAFF`/`VIEWER`), IMEI masking, approval TTL/replay protection.
14. **Testing Summary:** Phase 10 (`32/32`), Phase 11 (`18/18`), Phase 12 (`17/17` + `12/12`), Phase 14 (`17/17`), Phase 15 (`11/11`), Phase 16 E2E.
15. **Live Demo & Results:** Latency (`0.01s–0.04s` REST, `~4–12s` LLM), VRAM (`~5.0 GB` serialized), 0 console errors.
16. **Limitations:** Single-GPU serialization, `sessionStorage` JWT trade-off, read-only dealer ledger, local-first hosting.
17. **Future Improvements:** `HttpOnly` cookie auth, full dealer ledger CRUD, PostgreSQL migration, multi-GPU inference.
18. **Conclusion & Q&A:** Summary of all 5 completed CCP objectives.
