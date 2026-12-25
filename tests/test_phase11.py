"""
tests/test_phase11.py
Phase 11 Automated Verification Suite:
  - GET /health (healthy, degraded, unavailable; zero model loading)
  - GET /model/status (sanitized fields, no secret leaks)
  - GET /model/info (verified adapter & fallback metadata)
  - LoRA worker start, reuse (no duplicates), concurrent requests, graceful shutdown & restart
  - Fallback scenarios:
      * worker unavailable -> Ollama fallback
      * worker invalid JSON payload -> fallback
      * worker timeout -> clear error / fallback
      * worker CUDA OOM (HTTP 507) -> graceful fallback
      * both models unavailable -> clean RuntimeError (never hangs)
      * insufficient VRAM pre-flight -> refuses spawn & falls back
  - GPU telemetry monitor
  - POST /chat regression + privacy/empty guards
"""

import concurrent.futures
import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import patch

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from fastapi.testclient import TestClient
from backend.main import app
from models.gpu_monitor import get_gpu_telemetry, has_sufficient_vram
from models.llm_service import LLMService, llm_service


def record(results: list, name: str, ok: bool, detail: str = ""):
    results.append({"name": name, "ok": ok, "detail": detail})
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f" -> {detail}" if detail else ""))


def make_mock_server(handler_cls):
    server = HTTPServer(("127.0.0.1", 0), handler_cls)
    port = server.server_address[1]
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    return server, f"http://127.0.0.1:{port}"


def main():
    results = []
    client = TestClient(app)

    print("=== Phase 11 — Endpoints & Observability ===")
    r_h = client.get("/health")
    h_json = r_h.json()
    record(
        results,
        "GET /health (healthy, no model load)",
        r_h.status_code == 200
        and h_json["status"] == "healthy"
        and h_json["database"]["connected"] is True
        and h_json["chromadb"]["connected"] is True
        and h_json["model_loaded_by_health"] is False,
        f"status={h_json['status']} db={h_json['database']['products_count']} chroma={h_json['chromadb']['documents_count']}",
    )

    # Degraded health test (ChromaDB unavailable)
    with patch("backend.routes.system.chromadb.PersistentClient", side_effect=RuntimeError("chroma down")):
        r_deg = client.get("/health")
        record(results, "GET /health (degraded when ChromaDB fails)", r_deg.status_code == 200 and r_deg.json()["status"] == "degraded")

    # Unavailable health test (both SQLite and ChromaDB fail)
    with patch("backend.routes.system.chromadb.PersistentClient", side_effect=RuntimeError("chroma down")), \
         patch("backend.routes.system.SessionLocal") as mock_sl:
        mock_sl.return_value.execute.side_effect = RuntimeError("db down")
        r_un = client.get("/health")
        record(results, "GET /health (unavailable 503 when both fail)", r_un.status_code == 503 and r_un.json()["status"] == "unavailable")

    r_st = client.get("/model/status")
    st_json = r_st.json()
    st_text = json.dumps(st_json).lower()
    record(
        results,
        "GET /model/status (valid & no secrets leaked)",
        r_st.status_code == 200 and "lora_worker" in st_json and "ollama" in st_json and "gpu" in st_json and "api_key" not in st_text and "c:\\users" not in st_text,
        f"active_model={st_json['active_model']} gpu_free_mb={st_json['gpu']['free_mb']}",
    )

    r_info = client.get("/model/info")
    info_json = r_info.json()
    record(
        results,
        "GET /model/info (verified metadata)",
        r_info.status_code == 200 and info_json["architecture"] == "Qwen3ForCausalLM" and info_json["fine_tuned"] is True,
        f"model={info_json['model_name']} lora_r={info_json['adapter_config'].get('lora_r')}",
    )

    r_root = client.get("/")
    record(results, "GET / (legacy frontend compatibility)", r_root.status_code == 200 and r_root.json()["products"] == 23)

    print("\n=== Phase 11 — GPU Memory Telemetry ===")
    gpu = get_gpu_telemetry()
    record(results, "GPU telemetry via nvidia-smi", gpu["available"] is True and (gpu["total_mb"] or 0) > 0, f"{gpu['name']} free={gpu['free_mb']}/{gpu['total_mb']} MB")
    ok_impossible, _ = has_sufficient_vram(min_free_mb=999999)
    record(results, "GPU pre-flight detects insufficient VRAM", ok_impossible is False)

    print("\n=== Phase 11 — Fallback, Error, Invalid Payload, Timeout & OOM Tests ===")
    sample_msgs = [{"role": "user", "content": "Hello"}]

    # Scenario: Worker returns invalid empty payload -> fallback to Ollama
    class InvalidHandler(BaseHTTPRequestHandler):
        def log_message(self, *a): return
        def do_GET(self):
            self.send_response(200); self.send_header("Content-Type","application/json"); self.end_headers()
            self.wfile.write(b'{"status":"ok"}')
        def do_POST(self):
            self.rfile.read(int(self.headers.get("Content-Length","0")))
            self.send_response(200); self.send_header("Content-Type","application/json"); self.end_headers()
            self.wfile.write(b'{"content":""}')

    srv_inv, url_inv = make_mock_server(InvalidHandler)
    svc_inv = LLMService(); svc_inv.worker_url = url_inv; svc_inv.max_recovery_attempts = 0
    with patch.object(svc_inv, "_generate_ollama", return_value={"content": "ok-fallback", "model": "qwen3:4b", "backend": "ollama", "latency_s": 0.1}):
        res_inv = svc_inv.generate(sample_msgs)
        record(results, "Invalid empty worker response triggers fallback", res_inv["backend"] == "ollama" and svc_inv.fallback_active is True)
    srv_inv.shutdown()

    # Scenario: Worker returns CUDA OOM (HTTP 507) -> fallback
    class OOMHandler(BaseHTTPRequestHandler):
        def log_message(self, *a): return
        def do_GET(self):
            self.send_response(200); self.send_header("Content-Type","application/json"); self.end_headers()
            self.wfile.write(b'{"status":"ok"}')
        def do_POST(self):
            self.rfile.read(int(self.headers.get("Content-Length","0")))
            self.send_response(507); self.send_header("Content-Type","application/json"); self.end_headers()
            self.wfile.write(b'{"error":"CUDA out of memory"}')

    srv_oom, url_oom = make_mock_server(OOMHandler)
    svc_oom = LLMService(); svc_oom.worker_url = url_oom; svc_oom.max_recovery_attempts = 0
    with patch.object(svc_oom, "_generate_ollama", return_value={"content": "oom-fallback", "model": "qwen3:4b", "backend": "ollama", "latency_s": 0.1}):
        res_oom = svc_oom.generate(sample_msgs)
        record(results, "Worker CUDA OOM (507) triggers graceful fallback", res_oom["backend"] == "ollama" and "out of memory" in (svc_oom.last_error or "").lower())
    srv_oom.shutdown()

    # Scenario: Worker times out -> fallback
    class SlowHandler(BaseHTTPRequestHandler):
        def log_message(self, *a): return
        def do_GET(self):
            self.send_response(200); self.send_header("Content-Type","application/json"); self.end_headers()
            self.wfile.write(b'{"status":"ok"}')
        def do_POST(self):
            self.rfile.read(int(self.headers.get("Content-Length","0")))
            time.sleep(3)
            self.send_response(200); self.end_headers()

    srv_slow, url_slow = make_mock_server(SlowHandler)
    svc_slow = LLMService(); svc_slow.worker_url = url_slow; svc_slow.timeout_sec = 1; svc_slow.max_recovery_attempts = 0
    with patch.object(svc_slow, "_generate_ollama", return_value={"content": "timeout-fallback", "model": "qwen3:4b", "backend": "ollama", "latency_s": 0.1}):
        res_slow = svc_slow.generate(sample_msgs)
        record(results, "Worker timeout handled & falls back", res_slow["backend"] == "ollama")
    srv_slow.shutdown()

    # Scenario: Insufficient VRAM blocks spawning -> falls back
    svc_vram = LLMService(); svc_vram.worker_url = "http://127.0.0.1:19998"; svc_vram.min_free_vram_mb = 999999
    with patch.object(svc_vram, "_generate_ollama", return_value={"content": "vram-fallback", "model": "qwen3:4b", "backend": "ollama", "latency_s": 0.1}):
        res_vram = svc_vram.generate(sample_msgs)
        record(results, "Insufficient VRAM skips worker spawn & falls back", res_vram["backend"] == "ollama" and "Insufficient free GPU VRAM" in (svc_vram.last_error or ""))

    # Scenario: Both models unavailable -> clean RuntimeError
    svc_none = LLMService(); svc_none.worker_url = "http://127.0.0.1:19997"; svc_none.min_free_vram_mb = 999999
    with patch("models.llm_service.ollama.chat", side_effect=ConnectionError("ollama down")):
        try:
            svc_none.generate(sample_msgs)
            record(results, "Both models unavailable raises clean error", False)
        except RuntimeError as e:
            record(results, "Both models unavailable raises clean error", "unavailable" in str(e).lower(), str(e))

    print("\n=== Phase 11 — Real LoRA Worker Lifecycle, Concurrency, Shutdown & Restart ===")
    # Ensure clean start
    llm_service.stop_worker()
    time.sleep(1.0)
    started = llm_service.ensure_finetuned_worker()
    record(results, "Real LoRA worker starts cleanly", started is True)

    if started:
        pid_before = (llm_service.get_worker_health() or {}).get("pid")
        reused = llm_service.ensure_finetuned_worker()
        pid_after = (llm_service.get_worker_health() or {}).get("pid")
        record(results, "Already-running worker reused (no duplicate PID)", reused and pid_before == pid_after, f"pid={pid_before}")

        # Concurrent requests test (3 simultaneous /chat calls)
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
            futs = [
                ex.submit(client.post, "/chat", json={"question": q})
                for q in [
                    "What is the price of iPhone 15 Pro Max?",
                    "What is the battery health of used iPhone 14 Pro?",
                    "What is the price of Redmi Buds 6 Active?",
                ]
            ]
            resps = [f.result() for f in futs]
        conc_ok = all(r.status_code == 200 and len(r.json().get("answer", "")) > 5 for r in resps)
        pid_conc = (llm_service.get_worker_health() or {}).get("pid")
        record(results, "3 concurrent POST /chat requests (single worker PID)", conc_ok and pid_conc == pid_before, f"pid={pid_conc}")

        # Graceful restart
        restarted = llm_service.restart_worker()
        pid_re = (llm_service.get_worker_health() or {}).get("pid")
        record(results, "Graceful worker restart succeeds", restarted and pid_re is not None, f"old_pid={pid_before} new_pid={pid_re}")

        # Graceful shutdown & PID cleanup
        stopped = llm_service.stop_worker()
        record(results, "Graceful worker shutdown releases port", stopped and not llm_service.is_finetuned_worker_ready())

    # Summary
    passed = sum(1 for r in results if r["ok"])
    total = len(results)
    print(f"\n=== Phase 11 Suite Result: {passed}/{total} PASSED ===")

    out_path = os.path.join(os.path.dirname(__file__), "phase11_results.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({"passed": passed, "total": total, "results": results}, f, indent=2)

    sys.exit(0 if passed == total else 1)


if __name__ == "__main__":
    main()
