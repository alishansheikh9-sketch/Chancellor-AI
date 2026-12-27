# Phase 15 — Performance Report

**Hardware:** NVIDIA GeForce RTX 5060 (8,151 MiB VRAM), Python 3.11.9.

## Live Measurements (`run_services.bat` + LoRA Worker `:11435`)
| Operation | Latency | Notes |
| :--- | :---: | :--- |
| RAG `POST /chat` | `11.304s` | Existing RAG endpoint remains healthy |
| Agent Read-Only (`compare_products`) | `12.442s` | LangGraph → LoRA worker (`finetuned`) |
| Agent Write Proposal (`propose_update_stock`) | `1.937s` | Single-step proposal → `needs_approval` |
| Approval Execution (`/approve`) | `0.024s` | Direct SQLite transactional execution |
| Agent `n = 3` Concurrent `/agent/run` | `6.300s` total | 3/3 `completed`, 0 errors/timeouts |
| GPU VRAM under Load | `7,654 MiB` used / `242 MiB` free | 35% GPU util; single LoRA worker reused (`0` duplicate models) |

## Resource Protections
- `AGENT_MAX_ITERATIONS=6` (clamped `1..10`) prevents infinite tool loops.
- `AGENT_TIMEOUT_SEC=75` prevents hung worker calls.
- `models/llm_service.py` reuses the single `:11435` LoRA worker and falls back to Ollama `qwen3:4b` when needed.
