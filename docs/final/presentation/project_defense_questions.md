# Chancellor AI — Project Defense & Viva Questions (45 Q&As)

### Core Architecture & Python / FastAPI / React
1. **Q: What problem does Chancellor AI solve?**  
   A: It automates mobile shop customer support and staff operations (inventory, sales, IMEI tracking, exchanges) while preventing LLM price/stock hallucinations and enforcing RBAC security.
2. **Q: Why did you choose FastAPI for the backend?**  
   A: FastAPI provides high-performance ASGI routing, automatic Pydantic v2 request/response validation, dependency injection for JWT RBAC, and built-in OpenAPI `/docs`.
3. **Q: How does React communicate with FastAPI?**  
   A: Through a centralized `fetch` client (`frontend/src/api/client.js`) reading `VITE_API_BASE_URL`, attaching `Authorization: Bearer <token>`, and normalizing HTTP errors (`401`, `403`, `422`, `429`, `500`).
4. **Q: Why use `sessionStorage` instead of `localStorage` for the JWT?**  
   A: `sessionStorage` clears automatically when the browser tab closes, reducing persistent token exposure compared to `localStorage` (though `HttpOnly` cookies are noted as the next hardening step against XSS).
5. **Q: How do you prevent duplicate sales on slow networks?**  
   A: The frontend generates a UUID `idempotency_key` per sale attempt and reuses it on retry; the backend enforces uniqueness on `Sale.idempotency_key` and returns `409 Conflict` on duplicates.

### LLMs, Qwen3-4B & CUDA
6. **Q: Why did you select Qwen3-4B?**  
   A: At 4B parameters in 4-bit quantization (`~3.69 GB` VRAM), it fits comfortably on an 8 GB RTX 5060 while delivering strong instruction following, tool-calling, and English/Roman Urdu support.
7. **Q: What is CUDA and how does PyTorch use your RTX 5060?**  
   A: CUDA is NVIDIA's parallel computing platform; `.venv-finetuning` uses PyTorch `2.11.0+cu128` (CUDA 12.8) supporting Blackwell (`sm_120`) kernels.
8. **Q: Why keep `.venv-finetuning` separate from the main Python environment?**  
   A: Heavy GPU packages (Unsloth, BitsAndBytes, CUDA PyTorch) have strict version pins that could conflict with FastAPI/ChromaDB dependencies.
9. **Q: Why did you add `LLM_MAX_CONCURRENT=1` in `LLMService`?**  
   A: Concurrent GPU requests previously spiked VRAM to `7,654 / 8,151 MiB`. Serializing inference via a semaphore keeps VRAM around `~5.0 GB` with `~2.8 GB` headroom and zero OOMs.
10. **Q: What happens if the LoRA worker crashes or runs out of VRAM?**  
    A: `LLMService` catches the error/OOM (`507`), attempts controlled recovery if configured, and automatically falls back to Ollama `qwen3:4b` on `:11434`.

### RAG, Embeddings, ChromaDB & SQLite
11. **Q: What is RAG and why is it needed if the model is fine-tuned?**  
    A: Retrieval-Augmented Generation injects up-to-date retrieved context at query time. Fine-tuning teaches domain style and terminology, whereas RAG + SQLite provide live, changing prices and stock.
12. **Q: Which embedding model do you use and what dimension is it?**  
    A: `all-MiniLM-L6-v2` from Sentence Transformers, producing 384-dimensional dense vectors.
13. **Q: Why use Cosine distance in ChromaDB?**  
    A: Cosine distance measures semantic orientation regardless of document length, allowing a clean relevance threshold (`0.60`).
14. **Q: How do you prevent stale prices in ChromaDB?**  
    A: ChromaDB is used for semantic candidate retrieval, and live prices/stock are always fetched from SQLite (`chancellor.db`) before building the prompt; `rag/sync_rag.py` also syncs CRUD changes.
15. **Q: How does the system handle unknown or out-of-stock products?**  
    A: Retrieval returns no match (or `stock=0`), and strict grounding rules instruct the model to state the item is unlisted or out of stock rather than inventing specs or prices.
16. **Q: Why SQLite instead of SQL Server/PostgreSQL for local deployment?**  
    A: SQLite provides zero-configuration, ACID-compliant local persistence (`chancellor.db`), while SQLAlchemy `DATABASE_URL` makes migrating to PostgreSQL/SQL Server straightforward.
17. **Q: How do you guarantee atomic transactions for sales and exchanges?**  
    A: Sale creation, stock deduction, IMEI status update (`sold`), and `StockLog` insertion run inside one SQLAlchemy transaction with `db.rollback()` on any error.
18. **Q: How do you verify SQLite database integrity?**  
    A: Using `PRAGMA integrity_check;` and `PRAGMA foreign_key_check;`, plus verified `.backup()` snapshots under `backups/`.

### Fine-Tuning (LoRA & QLoRA)
19. **Q: What is the difference between full fine-tuning, LoRA, and QLoRA?**  
    A: Full fine-tuning updates all weights; LoRA freezes base weights and trains small low-rank adapter matrices (`r=16`); QLoRA quantizes the base model to 4-bit NF4 first so training fits in 8 GB VRAM.
20. **Q: What format was your fine-tuning dataset in?**  
    A: ChatML JSONL (`finetuning/dataset.jsonl`) with system/user/assistant turns, split into training and validation sets.
21. **Q: Why did you avoid training prices and stock numbers into LoRA weights?**  
    A: Prices and stock change daily; memorizing them in weights causes stale hallucinations.
22. **Q: How did you verify the trained LoRA adapter?**  
    A: By reloading `finetuning/chancellor_lora/` in a fresh Python process and running base-vs-fine-tuned evaluation.

### LangGraph, AI Agents & Human-in-the-Loop
23. **Q: What is the difference between your RAG chatbot (`POST /chat`) and the Agent (`POST /agent/run`)?**  
    A: `/chat` is a public single-turn RAG pipeline; `/agent/run` is an authenticated LangGraph `StateGraph` that selects and executes multiple tools, generates reports, and proposes mutations with human approval.
24. **Q: What is LangGraph?**  
    A: A stateful graph orchestration framework (`StateGraph`, nodes, conditional edges) for building cyclic multi-step LLM agent workflows.
25. **Q: List the read-only and reporting tools in `agents/tools.py`.**  
    A: `search_inventory`, `get_product`, `check_stock`, `rag_search`, `list_out_of_stock`, `get_all_brands`, `compare_products`, `get_low_stock_report`, `get_inventory_summary`, and `get_sales_report` (`ADMIN`/`MANAGER` only).
26. **Q: How do you prevent infinite agent loops?**  
    A: `AGENT_MAX_ITERATIONS=6` (clamped `1..10`) and LangGraph `recursion_limit`, plus `AGENT_TIMEOUT_SEC=75`.
27. **Q: How does Human-in-the-Loop (HITL) approval work?**  
    A: Write tools (`propose_*`) never mutate the DB; they create a pending `AgentApproval` record (`30`-min TTL) and return `needs_approval` until an `ADMIN` or `MANAGER` approves or rejects it.
28. **Q: How do you prevent approval argument tampering?**  
    A: On `/approve`, the backend ignores any client-supplied arguments and executes **only** the server-stored `validated_args_json` created when the proposal was validated.
29. **Q: How do you prevent approval replay attacks?**  
    A: Once an approval is `approved_executed` or `rejected`, any subsequent `/approve` call returns `409 Conflict`. Expired approvals return `410 Gone`.
30. **Q: Does LangGraph load a second copy of Qwen3-4B into GPU memory?**  
    A: No. `agents/graph.py` calls the existing `models/llm_service.py` singleton, reusing the `:11435` LoRA worker or `:11434` Ollama fallback.

### Security, RBAC & Privacy
31. **Q: How are passwords stored?**  
    A: Hashed with `bcrypt` (salted adaptive hashing); plaintext passwords are never stored or logged.
32. **Q: How does JWT authentication work?**  
    A: `/auth/login` issues an `HS256`-signed JWT with `sub`, `role`, and `exp`; protected routes verify signature and expiration on every request.
33. **Q: Explain your 4 RBAC roles.**  
    A: `ADMIN` (full control + unmasked IMEIs + backups + user registration), `MANAGER` (CRUD + approvals + masked IMEIs), `STAFF` (sales/stock/IMEI ops + propose-only), `VIEWER` (read-only).
34. **Q: How is RBAC enforced?**  
    A: Server-side via FastAPI `Depends(require_roles(...))` and `get_tools_for_role(user.role)`—never relying only on frontend button hiding.
35. **Q: How is IMEI privacy protected?**  
    A: Public `/chat` and `/agent/run` block bulk IMEI extraction; `chroma_db/` and `audit_logs` never store raw IMEIs; non-`ADMIN` staff see masked IMEIs (`9900*******9001`).
36. **Q: How do you protect against SQL injection?**  
    A: All database queries use SQLAlchemy ORM parameterized bindings; raw SQL string concatenation is never used.
37. **Q: How do you prevent brute-force login attacks?**  
    A: Sliding-window rate limiting on `/auth/login` returns `429 Too Many Requests` after exceeding `LOGIN_RATE_LIMIT_MAX`.
38. **Q: How do you mitigate prompt injection?**  
    A: Server-side regex/keyword guards block SQL/shell/secret-extraction payloads, tool access is gated by JWT role, and retrieved text is treated as untrusted data.

### Deployment, Testing & Limitations
39. **Q: How is the application started and stopped locally on Windows?**  
    A: `start_chancellor.bat` starts all services with readiness checks, `check_chancellor.bat` verifies health, and `stop_chancellor.bat` stops only Chancellor AI processes cleanly.
40. **Q: Why can't the LoRA worker run on a serverless platform like Vercel?**  
    A: Serverless functions lack persistent GPU VRAM and long-lived model processes; Vercel hosts the static React frontend while FastAPI + the LoRA worker require a persistent GPU VM.
41. **Q: How did you separate demo data from real shop data during testing?**  
    A: Automated and E2E suites copy `chancellor.db` to isolated temporary databases (`DATABASE_URL=sqlite:///.../temp.db`), leaving `chancellor.db` and `backups/` untouched.
42. **Q: What is the difference between `seed_demo_data.py` and `init_production_db.py`?**  
    A: `seed_demo_data.py` adds fictional demo sales/IMEIs/dealers for university demos; `init_production_db.py` initializes only the 23 catalog products and an env-configured `ADMIN` user.
43. **Q: What testing was performed across the project?**  
    A: Unit, integration, RBAC (`12/12`), RAG (`32/32`), runtime/fallback (`18/18`), DB rollback (`17/17`), Agent/HITL (`11/11`), concurrency, and multi-viewport browser E2E testing.
44. **Q: What are the main remaining limitations?**  
    A: Single-GPU inference serialization limits high concurrency, `sessionStorage` JWT has XSS trade-offs vs `HttpOnly` cookies, and dealer purchase/payment CRUD is read-only.
45. **Q: What would you add in a future v2.0 release?**  
    A: `HttpOnly` cookie auth, full dealer purchase/payment ledger CRUD, PostgreSQL migration, and vLLM/TGI multi-GPU serving.
