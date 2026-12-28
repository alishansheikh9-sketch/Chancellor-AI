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
