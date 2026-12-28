"""
scripts/check_chancellor.py
Health-check runner invoked by check_chancellor.bat.
Verifies Frontend (:5173), FastAPI /health + SQLite + ChromaDB, Model Worker (:11435) & Ollama (:11434), and Agent API.
"""

import json
import sys
import urllib.error
import urllib.request


def main() -> int:
    all_ok = True

    def check(name: str, fn):
        nonlocal all_ok
        try:
            print(f"  [PASS] {name} -> {fn()}")
        except Exception as exc:
            all_ok = False
            print(f"  [FAIL] {name} -> {exc}")

    def chk_frontend():
        with urllib.request.urlopen("http://127.0.0.1:5173/", timeout=4) as r:
            if r.status != 200:
                raise RuntimeError(f"HTTP {r.status}")
            return "HTTP 200 OK"

    def chk_health():
        with urllib.request.urlopen("http://127.0.0.1:8000/health", timeout=4) as r:
            d = json.loads(r.read().decode())
        if not d.get("database", {}).get("connected"):
            raise RuntimeError("SQLite disconnected")
        if not d.get("chromadb", {}).get("connected"):
            raise RuntimeError("ChromaDB disconnected")
        return (
            f"status={d.get('status')} "
            f"products={d['database'].get('products_count')} "
            f"chroma={d['chromadb'].get('documents_count')}"
        )

    def chk_model():
        with urllib.request.urlopen("http://127.0.0.1:8000/model/status", timeout=4) as r:
            d = json.loads(r.read().decode())
        if not d.get("model_ready") and not d.get("ollama", {}).get("available"):
            raise RuntimeError("Neither LoRA worker nor Ollama ready")
        return (
            f"lora={d.get('lora_worker', {}).get('status')} "
            f"ollama={d.get('ollama', {}).get('available')} "
            f"active={d.get('active_model')}"
        )

    def chk_agent():
        try:
            urllib.request.urlopen("http://127.0.0.1:8000/agent/status", timeout=4)
            raise RuntimeError("Expected 401 on unauthenticated /agent/status")
        except urllib.error.HTTPError as he:
            if he.code != 401:
                raise RuntimeError(f"Unexpected HTTP {he.code}")
            return "Auth-protected (401 OK)"

    check("Frontend (:5173)", chk_frontend)
    check("FastAPI /health + SQLite + ChromaDB", chk_health)
    check("Model Worker (:11435) & Ollama (:11434)", chk_model)
    check("Agent API (/agent/status)", chk_agent)

    print("\nOVERALL HEALTH:", "PASS" if all_ok else "FAIL")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
