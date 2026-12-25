"""
models/lora_worker.py
Hardened local HTTP inference worker for the Phase 9 fine-tuned Qwen3-4B LoRA adapter.
Runs inside `.venv-finetuning` so FastAPI/RAG stays decoupled and the 4-bit model stays warm in VRAM.

Endpoints:
  GET  /health   -> readiness, GPU VRAM usage, request metrics
  POST /generate -> {"messages": [...], "max_new_tokens": 240, "temperature": 0.1}
  POST /shutdown -> graceful worker exit (releases VRAM & removes PID file)
"""

import atexit
import datetime
import json
import os
import signal
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import torch
from unsloth import FastLanguageModel
from unsloth.chat_templates import get_chat_template

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ADAPTER_DIR = os.getenv("LORA_ADAPTER_PATH", os.path.join(ROOT_DIR, "finetuning", "chancellor_lora"))
PID_FILE = os.path.join(ROOT_DIR, "models", ".lora_worker.pid")
HOST = os.getenv("LORA_WORKER_HOST", "127.0.0.1")
PORT = int(os.getenv("LORA_WORKER_PORT", "11435"))

MODEL = None
TOKENIZER = None
GEN_LOCK = threading.Lock()
SERVER = None

STATE = {
    "status": "loading",
    "started_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "load_time_s": None,
    "requests_served": 0,
    "errors_count": 0,
    "last_inference_at": None,
}


def _utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _write_pid():
    try:
        with open(PID_FILE, "w", encoding="utf-8") as f:
            f.write(str(os.getpid()))
    except Exception:
        pass


def _cleanup_pid():
    try:
        if os.path.exists(PID_FILE):
            with open(PID_FILE, "r", encoding="utf-8") as f:
                recorded = f.read().strip()
            if recorded == str(os.getpid()):
                os.remove(PID_FILE)
    except Exception:
        pass


def load_model():
    global MODEL, TOKENIZER
    if not os.path.exists(ADAPTER_DIR):
        raise FileNotFoundError("LoRA adapter directory is missing.")
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU is not available for LoRA worker.")

    t0 = time.time()
    print("[LoRA Worker] Loading fine-tuned Qwen3-4B LoRA adapter...")
    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name=ADAPTER_DIR,
        max_seq_length=1024,
        dtype=None,
        load_in_4bit=True,
    )
    tokenizer = get_chat_template(tokenizer, chat_template="qwen-2.5")
    FastLanguageModel.for_inference(model)

    MODEL = model
    TOKENIZER = tokenizer
    STATE["load_time_s"] = round(time.time() - t0, 2)
    STATE["status"] = "ok"
    vram_gb = round(torch.cuda.memory_allocated(0) / 1e9, 2)
    print(f"[LoRA Worker] Ready in {STATE['load_time_s']}s | VRAM allocated: {vram_gb} GB")


def _trigger_shutdown():
    global SERVER
    STATE["status"] = "stopping"
    if SERVER is not None:
        threading.Thread(target=SERVER.shutdown, daemon=True).start()


class LoRAHandler(BaseHTTPRequestHandler):
    def _send_json(self, code: int, payload: dict):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        return

    def do_GET(self):
        if self.path == "/health":
            vram_alloc = round(torch.cuda.memory_allocated(0) / 1e9, 2) if torch.cuda.is_available() else 0.0
            vram_reserved = round(torch.cuda.memory_reserved(0) / 1e9, 2) if torch.cuda.is_available() else 0.0
            self._send_json(200 if MODEL is not None else 503, {
                "status": STATE["status"],
                "model": "chancellor-qwen3-4b-lora",
                "device": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "cpu",
                "pid": os.getpid(),
                "vram_allocated_gb": vram_alloc,
                "vram_reserved_gb": vram_reserved,
                "load_time_s": STATE["load_time_s"],
                "started_at": STATE["started_at"],
                "requests_served": STATE["requests_served"],
                "errors_count": STATE["errors_count"],
                "last_inference_at": STATE["last_inference_at"],
            })
        else:
            self._send_json(404, {"error": "Not found"})

    def do_POST(self):
        if self.path == "/shutdown":
            self._send_json(200, {"status": "stopping", "pid": os.getpid()})
            _trigger_shutdown()
            return

        if self.path != "/generate":
            self._send_json(404, {"error": "Not found"})
            return

        if MODEL is None or TOKENIZER is None:
            self._send_json(503, {"error": "Model not ready"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length)
            data = json.loads(raw.decode("utf-8"))
            messages = data.get("messages")
            if not isinstance(messages, list) or not messages:
                self._send_json(400, {"error": "messages must be a non-empty list"})
                return

            max_new_tokens = max(1, min(int(data.get("max_new_tokens", 240)), 512))
            temperature = max(0.0, min(float(data.get("temperature", 0.1)), 2.0))

            with GEN_LOCK:
                prompt = TOKENIZER.apply_chat_template(
                    messages, tokenize=False, add_generation_prompt=True
                )
                inputs = TOKENIZER([prompt], return_tensors="pt").to("cuda")
                t0 = time.time()
                with torch.no_grad():
                    outputs = MODEL.generate(
                        **inputs,
                        max_new_tokens=max_new_tokens,
                        temperature=max(temperature, 0.01),
                        do_sample=temperature > 0.0,
                        pad_token_id=TOKENIZER.eos_token_id,
                    )
                gen_ids = outputs[0][inputs["input_ids"].shape[1]:]
                text = TOKENIZER.decode(gen_ids, skip_special_tokens=True).strip()
                latency = round(time.time() - t0, 2)

            STATE["requests_served"] += 1
            STATE["last_inference_at"] = _utc_now()
            self._send_json(200, {
                "content": text,
                "latency_s": latency,
                "model": "chancellor-qwen3-4b-lora",
            })
        except torch.cuda.OutOfMemoryError:
            STATE["errors_count"] += 1
            torch.cuda.empty_cache()
            self._send_json(507, {"error": "CUDA out of memory", "code": "cuda_oom"})
        except (ValueError, json.JSONDecodeError):
            STATE["errors_count"] += 1
            self._send_json(400, {"error": "Invalid JSON payload"})
        except Exception as e:
            STATE["errors_count"] += 1
            print(f"[LoRA Worker] Generation error: {type(e).__name__}")
            self._send_json(500, {"error": f"Generation failed ({type(e).__name__})"})


def main():
    global SERVER
    _write_pid()
    atexit.register(_cleanup_pid)

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            signal.signal(sig, lambda *_: _trigger_shutdown())
        except Exception:
            pass

    try:
        load_model()
        SERVER = ThreadingHTTPServer((HOST, PORT), LoRAHandler)
        print(f"[LoRA Worker] Listening on http://{HOST}:{PORT} (PID {os.getpid()})")
        SERVER.serve_forever()
    finally:
        STATE["status"] = "stopped"
        if MODEL is not None and torch.cuda.is_available():
            try:
                torch.cuda.empty_cache()
            except Exception:
                pass
        _cleanup_pid()
        print("[LoRA Worker] Stopped cleanly.")


if __name__ == "__main__":
    main()
