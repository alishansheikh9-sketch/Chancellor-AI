# Phase 11 — Deployment & Runtime Reliability Audit

**Date:** 25 December 2026  
**GPU:** NVIDIA GeForce RTX 5060 (`8151 MiB` total, driver `616.92`)

## Existing State & Issues Identified

| Area | Current State | Risk / Issue | Phase 11 Fix |
| :--- | :--- | :--- | :--- |
| **Health Check** | Only `GET /` exists (checks SQLite + product count) | Does not check ChromaDB, timestamp, or distinguish `healthy` / `degraded` / `unavailable` | Add `GET /health` (zero model loading) |
| **Model Observability** | No model status/info endpoints | Clients cannot verify whether LoRA or Ollama is active/ready | Add `GET /model/status` & `GET /model/info` |
| **Duplicate Workers** | `ensure_finetuned_worker()` has no lock or PID tracking | Concurrent `/chat` calls can launch duplicate `lora_worker.py` processes | Add `threading.Lock`, PID file (`models/.lora_worker.pid`), and health pre-check |
| **Worker Shutdown** | No `POST /shutdown` or FastAPI `lifespan` hook | Backend restarts/stops can leave orphan workers holding ~4 GB VRAM | Add `POST /shutdown`, controlled `stop_worker()`, `restart_worker()`, and optional lifecycle flag |
| **Error & Payload Validation** | `_generate_finetuned()` assumes `res["content"]` exists | Invalid/malformed JSON or empty worker response isn't handled cleanly | Validate payload shape, enforce timeouts, track `last_successful_inference` & `last_error` |
| **GPU Monitoring** | No `nvidia-smi` telemetry or OOM handler | Cannot warn on low free VRAM or safely fall back on CUDA OOM | Add `models/gpu_monitor.py` (separate module) + explicit `OutOfMemoryError` handling |
| **Startup Scripts** | `run_backend.bat` launches `uvicorn` only | No duplicate-port check, Ollama check, readiness wait, or shutdown script | Upgrade `run_backend.bat`, add `run_services.bat` & `stop_services.bat` |
