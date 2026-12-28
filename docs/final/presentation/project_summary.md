# Chancellor AI — Executive Project Summary

- **Project:** Chancellor AI (University CCP Final Submission)
- **Domain:** Mobile & Electronics Retail/Wholesale Assistant (Chancellor Electronics, Saddar Mobile Market, Karachi)
- **5 CCP Objectives Achieved:**
  1. **Pretrained LLM:** Qwen3-4B (`unsloth/Qwen3-4B-Instruct-2507-unsloth-bnb-4bit` + `qwen3:4b` Ollama fallback) on RTX 5060 8 GB.
  2. **RAG:** `all-MiniLM-L6-v2` + ChromaDB (`23` products) grounded with live SQLite (`32/32` PASS).
  3. **Fine-Tuning:** QLoRA (`r=16`, ChatML) saved at `finetuning/chancellor_lora/`.
  4. **Deployment:** Unified `LLMService` (`:11435` LoRA worker + `:11434` Ollama fallback, `LLM_MAX_CONCURRENT=1`), FastAPI (`:8000`), React/Vite (`:5173`), Windows `start_chancellor.bat` / `check_chancellor.bat` / `stop_chancellor.bat`, and cloud config (`production.env.example`).
  5. **Agentic AI:** LangGraph `StateGraph` (`POST /agent/run`), 14 role-scoped tools, and persistent Human-in-the-Loop approvals (`30`-min TTL, `409` replay protection, server-validated execution).
