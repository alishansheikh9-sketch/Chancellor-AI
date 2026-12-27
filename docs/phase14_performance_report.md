# Phase 14 Performance Report — Chancellor AI

**Date:** 27 December 2026  
**Hardware:** NVIDIA GeForce RTX 5060 (8,151 MiB VRAM), Python 3.11.9, PyTorch `2.11.0+cu128`.

---

## 1. GPU & VRAM Measurements
| State | GPU Used VRAM | GPU Free VRAM | PyTorch Allocated | Notes |
| :--- | :---: | :---: | :---: | :--- |
| Baseline (Idle) | 517 MiB | 7,379 MiB | — | Before launching LoRA worker |
| LoRA Worker Loaded (`:11435`) | 4,265 MiB | 3,631 MiB | 3.69 GB | `unsloth/Qwen3-4B-Instruct-2507-unsloth-bnb-4bit` (`r=16`) |
| Under Concurrent `/chat` Load (`n=5`) | 4,816 MiB | 3,080 MiB | 3.69 GB | GPU Utilization: 34%, 0 OOM errors |

---

## 2. REST API Concurrency (`GET /inventory`)
Measured against live `run_services.bat` (`uvicorn` `:8000` + isolated SQLite DB):

| Concurrency (`n`) | Total Wall Time | Avg Latency | Max Latency | Error Rate |
| :---: | :---: | :---: | :---: | :---: |
| `n = 1` | 0.040s | 0.036s | 0.036s | 0% (0/1) |
| `n = 3` | 0.019s | 0.009s | 0.018s | 0% (0/3) |
| `n = 5` | 0.017s | 0.011s | 0.015s | 0% (0/5) |
| `n = 10` | 0.025s | 0.020s | 0.023s | 0% (0/10) |

---

## 3. AI Inference Concurrency (`POST /chat` via LoRA Worker)
Measured against live `run_services.bat` (`:8000` → `:11435` LoRA worker):

| Concurrency (`n`) | Total Wall Time | Avg Latency | Max Latency | Error Rate | Notes |
| :---: | :---: | :---: | :---: | :---: | :--- |
| `n = 1` (cold `all-MiniLM-L6-v2` load) | 19.966s | 19.966s | 19.966s | 0% (0/1) | Includes first-request embedding model load |
| `n = 3` (warm) | 11.239s | 7.438s | 11.238s | 0% (0/3) | Single worker PID serialized safely |
| `n = 5` (warm) | 19.494s | 12.072s | 19.494s | 0% (0/5) | 0 timeouts, 0 OOMs |
| `n = 10` (AI `/chat`) | — | — | — | Skipped | Intentionally skipped to avoid exceeding `LLM_TIMEOUT_SEC=60s` on single-GPU serialized queue |

---

## 4. Phase 10 Warm Single-Query Latency Summary
Across the 32-question `rag/test_phase10.py` benchmark, warm product queries averaged **~4.2s–8.8s** per request, while guard-blocked queries (privacy/OOD/unknown) returned in **0.01s–0.02s**.
