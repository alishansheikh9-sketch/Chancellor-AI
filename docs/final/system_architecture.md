# Chancellor AI — System Architecture

## 1. Overall System Architecture
```mermaid
flowchart LR
    UI["React 19 + Vite 8\nApple Glass SPA (:5173)"] -->|HTTPS / REST + Bearer JWT| API["FastAPI Backend (:8000)\nRBAC, Validation & Audit"]
    API -->|Public RAG /chat| RAG["ChromaDB + all-MiniLM-L6-v2\nSemantic Retrieval"]
    API -->|Business CRUD & Grounding| DB[("SQLite chancellor.db\nSource of Truth")]
    API -->|POST /agent/run| LG["LangGraph StateGraph\nRole-Scoped Tools + Limits"]
    LG -->|Serialized Queue LLM_MAX_CONCURRENT=1| LLM["LLMService\nmodels/llm_service.py"]
    LLM -->|Primary| LORA["Fine-Tuned Qwen3-4B LoRA Worker\n(:11435, .venv-finetuning)"]
    LLM -->|Fallback| OLL["Ollama qwen3:4b\n(:11434)"]
    LG -->|Sensitive Mutations| APR["Approval Service\n30-min TTL, Replay & Rollback"]
    APR -->|Approved Only| DB
```

## 2. RAG Pipeline
```mermaid
flowchart TD
    Q["Customer Question"] --> G["Privacy & Injection Guard"]
    G --> E["all-MiniLM-L6-v2 Embedding"]
    E --> C["ChromaDB Cosine Search (threshold 0.60)"]
    C --> S["Live SQLite Price & Stock Lookup"]
    S --> P["Grounded Prompt (Strict No-Hallucination Rules)"]
    P --> LLM["Qwen3-4B LoRA / Ollama Fallback"]
```

## 3. Fine-Tuning Workflow (QLoRA)
- **Base Model:** `unsloth/Qwen3-4B-Instruct-2507-unsloth-bnb-4bit`
- **Method:** QLoRA (4-bit NF4 quantization, LoRA `r=16`, `alpha=16`, ChatML format) in isolated `.venv-finetuning` (`PyTorch 2.11.0+cu128` on NVIDIA RTX 5060 8GB).
- **Adapter:** Saved in `finetuning/chancellor_lora/` and served by `models/lora_worker.py` on `127.0.0.1:11435`.
- **Design Rule:** Live prices, stock, and IMEIs are never memorized in model weights; they are always queried from SQLite at runtime.

## 4. LangGraph Agent & Human-in-the-Loop Approval Workflow
```mermaid
flowchart TD
    U["Authenticated User -> POST /agent/run"] --> AG["agent_node (LLMService)"]
    AG -->|Tool Call| TN["tools_node (Role-Scoped)"]
    TN -->|Read-Only / Report| AG
    TN -->|propose_* Mutation| PA["Create Pending AgentApproval (DB)"]
    PA -->|status=needs_approval| REV["ADMIN / MANAGER Review"]
    REV -->|Approve| EX["Execute Stored validated_args_json"]
    REV -->|Reject| RJ["Mark rejected (409 on replay)"]
    AG -->|Final Answer| END["status=completed"]
```

## 5. Database Relationship Overview
```mermaid
erDiagram
    PRODUCTS ||--o{ IMEI_REGISTRY : tracks
    PRODUCTS ||--o{ SALES : sold_in
    PRODUCTS ||--o{ STOCK_LOG : adjusts
    USERS ||--o{ SALES : records
    USERS ||--o{ AGENT_EXECUTIONS : runs
    USERS ||--o{ AGENT_APPROVALS : requests
    DEALERS ||--o{ DEALER_PURCHASES : supplies
    DEALERS ||--o{ DEALER_PAYMENTS : receives
```
