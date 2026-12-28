# Chancellor AI — Installation Guide

## 1. Hardware & Software Requirements
- **OS:** Windows 10/11 (64-bit)
- **GPU:** NVIDIA GPU with 8 GB+ VRAM (verified on NVIDIA GeForce RTX 5060, CUDA 12.8)
- **RAM:** 16 GB+ system RAM
- **Python:** `3.11.9` (64-bit)
- **Node.js:** `v18+` / `npm`
- **Ollama:** Installed locally (`ollama.exe`) with `qwen3:4b` pulled

## 2. Step-by-Step Setup
1. **Clone / Open Workspace:**
   ```powershell
   cd "c:\Users\alishan\Desktop\Chancellor AI"
   ```
2. **Core Python Dependencies:**
   ```powershell
   pip install -r requirements.txt
   ```
3. **Fine-Tuning / LoRA Worker Environment (`.venv-finetuning`):**
   - Already isolated in `.venv-finetuning` with PyTorch `2.11.0+cu128`, Unsloth, PEFT, BitsAndBytes, and Transformers (`finetuning/requirements_lock.txt`).
4. **Ollama Fallback Model:**
   ```powershell
   ollama pull qwen3:4b
   ```
5. **Frontend Dependencies:**
   ```powershell
   cd frontend
   npm.cmd install
   copy .env.example .env
   ```
6. **Environment Configuration:**
   ```powershell
   copy .env.example .env
   ```
   Set strong `JWT_SECRET_KEY`, `ADMIN_USERNAME`, and `ADMIN_PASSWORD` in `.env`.
7. **Database & Vector Store Initialization:**
   - **Clean Production DB:** `python backend/init_production_db.py`
   - **University Demo DB (optional fictional demo records):** `python backend/seed_demo_data.py`
   - **Rebuild ChromaDB (if needed):** `python rag/build_rag.py`

## 3. Running & Verifying Locally
- **Start All Services:** `start_chancellor.bat`
- **Check Health:** `check_chancellor.bat`
- **Stop All Services:** `stop_chancellor.bat`

## 4. Troubleshooting
- **PowerShell `npm.ps1` blocked:** Always use `npm.cmd` in PowerShell.
- **LoRA worker OOM / slow startup:** `LLMService` automatically falls back to Ollama `qwen3:4b` on `:11434`.
- **Port already in use:** Run `stop_chancellor.bat` before restarting.
