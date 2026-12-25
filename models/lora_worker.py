"""
models/lora_worker.py
Lightweight local HTTP inference worker for the Phase 9 fine-tuned Qwen3-4B LoRA adapter.
Runs inside `.venv-finetuning` using Python's built-in http.server (zero extra deps)
so the main FastAPI/RAG environment stays clean and the 4-bit model stays warm in VRAM.

Endpoints:
  GET  /health   -> model status, GPU info, VRAM usage
  POST /generate -> {"messages": [...], "max_new_tokens": 220, "temperature": 0.1}
"""

import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

os.environ["HF_HUB_OFFLINE"] = os.getenv("HF_HUB_OFFLINE", "1")
os.environ["TRANSFORMERS_OFFLINE"] = os.getenv("TRANSFORMERS_OFFLINE", "1")
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import torch
from unsloth import FastLanguageModel
from unsloth.chat_templates import get_chat_template

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ADAPTER_DIR = os.getenv("LORA_ADAPTER_PATH", os.path.join(ROOT_DIR, "finetuning", "chancellor_lora"))
HOST = os.getenv("LORA_WORKER_HOST", "127.0.0.1")
PORT = int(os.getenv("LORA_WORKER_PORT", "11435"))

MODEL = None
TOKENIZER = None
GEN_LOCK = threading.Lock()
LOAD_TIME = None


def load_model():
    global MODEL, TOKENIZER, LOAD_TIME
    if not os.path.exists(ADAPTER_DIR):
        raise FileNotFoundError(f"Adapter directory not found: {ADAPTER_DIR}")
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU is not available for LoRA worker.")

    t0 = time.time()
    print(f"[LoRA Worker] Loading fine-tuned adapter from {ADAPTER_DIR} ...")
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
    LOAD_TIME = round(time.time() - t0, 2)
    vram_gb = round(torch.cuda.memory_allocated(0) / 1e9, 2)
    print(f"[LoRA Worker] Ready in {LOAD_TIME}s | GPU: {torch.cuda.get_device_name(0)} | VRAM: {vram_gb} GB")


class LoRAHandler(BaseHTTPRequestHandler):
    def _send_json(self, code: int, payload: dict):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        # Suppress noisy HTTP access logs; only print explicit worker logs
        return

    def do_GET(self):
        if self.path == "/health":
            vram_used = round(torch.cuda.memory_allocated(0) / 1e9, 2) if torch.cuda.is_available() else 0.0
            self._send_json(200, {
                "status": "ok" if MODEL is not None else "loading",
                "model": "chancellor-qwen3-4b-lora",
                "adapter_dir": ADAPTER_DIR,
                "device": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "cpu",
                "vram_allocated_gb": vram_used,
                "load_time_s": LOAD_TIME,
            })
        else:
            self._send_json(404, {"error": "Not found"})

    def do_POST(self):
        if self.path != "/generate":
            self._send_json(404, {"error": "Not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length)
            data = json.loads(raw.decode("utf-8"))
            messages = data.get("messages", [])
            max_new_tokens = int(data.get("max_new_tokens", 220))
            temperature = float(data.get("temperature", 0.1))

            if not messages:
                self._send_json(400, {"error": "messages list is required"})
                return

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

            self._send_json(200, {
                "content": text,
                "latency_s": latency,
                "model": "chancellor-qwen3-4b-lora",
            })
        except Exception as e:
            self._send_json(500, {"error": str(e)})


if __name__ == "__main__":
    load_model()
    server = ThreadingHTTPServer((HOST, PORT), LoRAHandler)
    print(f"[LoRA Worker] Listening on http://{HOST}:{PORT}")
    server.serve_forever()
