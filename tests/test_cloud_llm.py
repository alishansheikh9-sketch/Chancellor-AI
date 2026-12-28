"""
tests/test_cloud_llm.py
Targeted test for Option B (Cloud LLM API mode & fallback in models/llm_service.py).
Uses a local mock OpenAI-compatible HTTP server so zero external network/keys are needed.
"""

import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from models.llm_service import LLMService


class MockOpenAIHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(length).decode("utf-8"))
        auth = self.headers.get("Authorization", "")
        if auth != "Bearer test-cloud-secret-key":
            self.send_response(401)
            self.end_headers()
            return
        resp = {
            "id": "chatcmpl-mock",
            "choices": [
                {
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": f"Mock Cloud Reply for model={body.get('model')}",
                    },
                }
            ],
        }
        raw = json.dumps(resp).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


def main():
    srv = HTTPServer(("127.0.0.1", 0), MockOpenAIHandler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()

    try:
        svc = LLMService()
        svc.backend_mode = "cloud"
        svc.cloud_api_key = "test-cloud-secret-key"
        svc.cloud_base_url = f"http://127.0.0.1:{port}/v1/chat/completions"
        svc.cloud_model = "llama-3.1-8b-instant"

        res = svc.generate([{"role": "user", "content": "Hello"}])
        assert res["backend"] == "cloud"
        assert "llama-3.1-8b-instant" in res["content"]
        print("  [PASS] MODEL_BACKEND=cloud direct inference")

        # Verify get_status reports ready=True without leaking API key
        st = svc.get_status()
        assert st["model_ready"] is True
        assert st["active_model"] == "llama-3.1-8b-instant"
        assert "test-cloud-secret-key" not in json.dumps(st)
        print("  [PASS] get_status() ready=True and zero API key leakage")

        # Verify auto mode falls back to cloud if LoRA & Ollama fail
        svc2 = LLMService()
        svc2.backend_mode = "auto"
        svc2.worker_url = "http://127.0.0.1:59998"
        svc2.min_free_vram_mb = 999999
        svc2.cloud_api_key = "test-cloud-secret-key"
        svc2.cloud_base_url = f"http://127.0.0.1:{port}/v1/chat/completions"
        svc2.cloud_model = "llama-3.1-8b-instant"
        # Force ollama fail by temporarily pointing _generate_ollama to raise
        svc2._generate_ollama = lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("Ollama offline"))
        res2 = svc2.generate([{"role": "user", "content": "Fallback test"}])
        assert res2["backend"] == "cloud"
        assert svc2.fallback_active is True
        print("  [PASS] auto mode falls back to Cloud LLM when local GPU/Ollama unavailable")
        print("\n=== Cloud LLM Suite: 3/3 PASSED ===")
    finally:
        srv.shutdown()


if __name__ == "__main__":
    main()
