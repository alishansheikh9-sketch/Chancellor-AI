# Chancellor AI — Deployment Guide

## 1. Local Windows Deployment (Verified for University Demo)
Use the three root scripts:
- **Start:** `start_chancellor.bat` — checks Python/Node/Ollama/`qwen3:4b`, starts LoRA worker (`:11435`), FastAPI (`:8000`), and Vite (`:5173`), waits for readiness, and prints URLs.
- **Health Check:** `check_chancellor.bat` — runs `scripts/check_chancellor.py` and reports `PASS`/`FAIL` for Frontend, `/health` (SQLite + ChromaDB), Model Worker/Ollama, and `/agent/status`.
- **Shutdown:** `stop_chancellor.bat` — stops only Chancellor AI frontend, backend, and LoRA worker processes and cleans up `.pid` files while preserving databases, models, and Ollama.

## 2. Cloud Deployment Architecture (Status: PREPARED — Not Hosted)
> **Important:** Cloud hosting is **prepared** in configuration (`production.env.example`) and documented below; no paid cloud resources were provisioned.

| Component | Recommended Host | Notes |
| :--- | :--- | :--- |
| **Frontend** | Vercel / Cloudflare Pages | Build `frontend/` (`npm run build`), set `VITE_API_BASE_URL=https://api.<domain>` |
| **Backend + LangGraph** | Persistent Linux VPS / GPU VM | Run `uvicorn backend.main:app --host 0.0.0.0 --port 8000` behind Nginx/Caddy HTTPS |
| **LoRA Worker / Ollama** | Same GPU VM (8GB+ VRAM) | Bind `127.0.0.1:11435` & `127.0.0.1:11434` **locally only**; never expose publicly |
| **Persistent Storage** | Mounted SSD Volume | Store `chancellor.db`, `chroma_db/`, and `backups/` outside ephemeral containers |

## 3. Production Security Checklist
1. Copy `production.env.example` to `.env` on the server and generate a 64-char `JWT_SECRET_KEY`.
2. Set `CORS_ORIGINS` to the exact HTTPS frontend origin (no `*`).
3. Put Nginx/Caddy in front of FastAPI with TLS/HTTPS (`443 -> 127.0.0.1:8000`).
4. Schedule daily `POST /admin/backup` or `sqlite3 .backup` cron jobs to off-host storage.
5. Never expose ports `11435` (LoRA worker) or `11434` (Ollama) to the public internet.

---

## 4. Option B — Free 24/7 Cloud Deployment (Hugging Face Spaces Docker + Netlify)

This repository includes `Dockerfile`, `.dockerignore`, `docker-compose.yml`, and `netlify.toml` for zero-cost 24/7 cloud hosting:

### Step 1: Get a Free LLM API Key (for CPU-only Docker)
1. Create a free account on **Groq** (`https://console.groq.com/`) and generate an API key (free tier supports `llama-3.1-8b-instant` / OpenAI-compatible endpoint).

### Step 2: Deploy Backend + RAG + SQLite on Hugging Face Spaces (Free 16 GB RAM Docker)
1. Create a new **Space** on Hugging Face (`https://huggingface.co/new-space`), choose **Docker** (Blank) SDK, and **CPU Basic (16 GB RAM — Free)**.
2. Push this repository (or upload `Dockerfile`, `requirements.txt`, `backend/`, `agents/`, `models/`, `rag/`, `dataset/`, `chat_rag.py`).
3. In **Space Settings → Variables and Secrets**, add:
   - `MODEL_BACKEND=cloud`
   - `CLOUD_LLM_API_KEY=<your-groq-key>` (Secret)
   - `CLOUD_LLM_BASE_URL=https://api.groq.com/openai/v1/chat/completions`
   - `CLOUD_LLM_MODEL=llama-3.1-8b-instant`
   - `JWT_SECRET_KEY=<64-char-random-hex>` (Secret)
   - `ADMIN_USERNAME=admin`
   - `ADMIN_PASSWORD=<strong-admin-password>` (Secret)
   - `CORS_ORIGINS=https://<your-site>.netlify.app`
4. Your backend will build and run on port `7860` (`https://<your-user>-<space>.hf.space`).

### Step 3: Deploy Frontend on Netlify (Free HTTPS)
1. Connect this Git repository to **Netlify** (`netlify.toml` automatically sets `base = "frontend"`, `command = "npm run build"`, `publish = "dist"`, and SPA redirects).
2. In **Netlify → Site configuration → Environment variables**, set:
   - `VITE_API_BASE_URL=https://<your-user>-<space>.hf.space`
3. Trigger a deploy — your users can now access Chancellor AI 24/7 for free over HTTPS!

### Local Docker Test (`docker-compose.yml`)
When Docker Desktop is installed locally, run:
```bash
docker compose up --build
```
