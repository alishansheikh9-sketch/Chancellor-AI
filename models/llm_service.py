"""
models/llm_service.py
Unified Model Interface for Chancellor AI (Phase 10).

Supports:
  1. Fine-tuned Qwen3-4B LoRA (`finetuning/chancellor_lora/`) via `.venv-finetuning` worker
  2. Ollama fallback (`qwen3:4b`) when fine-tuned model/GPU is unavailable or disabled

Configuration via environment variables:
  MODEL_BACKEND      : "auto" (default) | "finetuned" | "ollama"
  LORA_WORKER_URL    : "http://127.0.0.1:11435"
  OLLAMA_MODEL       : "qwen3:4b"
  LLM_TIMEOUT_SEC    : "60"
"""

import json
import logging
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from typing import Dict, List, Optional

import ollama

logger = logging.getLogger("chancellor.llm")
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("[%(name)s] %(levelname)s: %(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
VENV_PYTHON = os.path.join(ROOT_DIR, ".venv-finetuning", "Scripts", "python.exe")
WORKER_SCRIPT = os.path.join(ROOT_DIR, "models", "lora_worker.py")
ADAPTER_DIR = os.path.join(ROOT_DIR, "finetuning", "chancellor_lora")


class LLMService:
    def __init__(self):
        self.backend_mode = os.getenv("MODEL_BACKEND", "auto").lower()
        self.worker_url = os.getenv("LORA_WORKER_URL", "http://127.0.0.1:11435").rstrip("/")
        self.ollama_model = os.getenv("OLLAMA_MODEL", "qwen3:4b")
        self.timeout_sec = int(os.getenv("LLM_TIMEOUT_SEC", "60"))
        self.last_error: Optional[str] = None
        self.active_backend: str = "uninitialized"
        self._worker_proc: Optional[subprocess.Popen] = None

    def _http_json(self, url: str, payload: Optional[dict] = None, timeout: int = 5) -> dict:
        if payload is None:
            req = urllib.request.Request(url, method="GET")
        else:
            data = json.dumps(payload).encode("utf-8")
            req = urllib.request.Request(
                url, data=data, headers={"Content-Type": "application/json"}, method="POST"
            )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def is_finetuned_worker_ready(self) -> bool:
        try:
            res = self._http_json(f"{self.worker_url}/health", timeout=2)
            return res.get("status") == "ok"
        except Exception:
            return False

    def ensure_finetuned_worker(self, startup_timeout: int = 40) -> bool:
        if self.is_finetuned_worker_ready():
            return True

        if not os.path.exists(VENV_PYTHON):
            self.last_error = f"Fine-tuning venv not found at {VENV_PYTHON}"
            return False
        if not os.path.exists(ADAPTER_DIR):
            self.last_error = f"LoRA adapter not found at {ADAPTER_DIR}"
            return False
        if not os.path.exists(WORKER_SCRIPT):
            self.last_error = f"LoRA worker script not found at {WORKER_SCRIPT}"
            return False

        # Start worker process if not already starting
        if self._worker_proc is None or self._worker_proc.poll() is not None:
            logger.info("Starting fine-tuned LoRA inference worker (.venv-finetuning)...")
            env = os.environ.copy()
            env.setdefault("HF_HUB_OFFLINE", "1")
            env.setdefault("TRANSFORMERS_OFFLINE", "1")
            creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            self._worker_proc = subprocess.Popen(
                [VENV_PYTHON, WORKER_SCRIPT],
                cwd=ROOT_DIR,
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=creation_flags,
            )

        deadline = time.time() + startup_timeout
        while time.time() < deadline:
            if self.is_finetuned_worker_ready():
                logger.info("Fine-tuned LoRA worker is online.")
                return True
            if self._worker_proc.poll() is not None:
                self.last_error = f"LoRA worker exited early with code {self._worker_proc.returncode}"
                return False
            time.sleep(1.0)

        self.last_error = f"LoRA worker startup timed out after {startup_timeout}s"
        return False

    def _generate_finetuned(self, messages: List[Dict[str, str]], temperature: float, max_tokens: int) -> dict:
        if not self.ensure_finetuned_worker():
            raise RuntimeError(self.last_error or "Fine-tuned worker unavailable")

        res = self._http_json(
            f"{self.worker_url}/generate",
            payload={
                "messages": messages,
                "temperature": temperature,
                "max_new_tokens": max_tokens,
            },
            timeout=self.timeout_sec,
        )
        self.active_backend = "finetuned"
        self.last_error = None
        return {
            "content": res["content"],
            "model": res.get("model", "chancellor-qwen3-4b-lora"),
            "backend": "finetuned",
            "latency_s": res.get("latency_s"),
        }

    def _generate_ollama(self, messages: List[Dict[str, str]], temperature: float) -> dict:
        t0 = time.time()
        response = ollama.chat(
            model=self.ollama_model,
            messages=messages,
            options={"temperature": temperature},
        )
        self.active_backend = "ollama"
        return {
            "content": response["message"]["content"],
            "model": self.ollama_model,
            "backend": "ollama",
            "latency_s": round(time.time() - t0, 2),
        }

    def generate(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.1,
        max_tokens: int = 240,
        backend_override: Optional[str] = None,
    ) -> dict:
        """
        Generate a response using the configured backend with automatic fallback to Ollama.
        Never crashes the app on model failure; raises RuntimeError only if ALL backends fail.
        """
        mode = (backend_override or self.backend_mode).lower()

        if mode == "ollama":
            return self._generate_ollama(messages, temperature)

        if mode in ("finetuned", "auto"):
            try:
                return self._generate_finetuned(messages, temperature, max_tokens)
            except Exception as e:
                self.last_error = str(e)
                logger.warning(f"Fine-tuned backend failed ({e}); falling back to Ollama ({self.ollama_model}).")
                if mode == "finetuned" and os.getenv("ALLOW_FALLBACK", "1") != "1":
                    raise
                return self._generate_ollama(messages, temperature)

        raise ValueError(f"Unsupported MODEL_BACKEND: {mode}")

    def get_status(self) -> dict:
        worker_ready = self.is_finetuned_worker_ready()
        ollama_ok = False
        try:
            ollama.list()
            ollama_ok = True
        except Exception:
            pass

        return {
            "configured_mode": self.backend_mode,
            "active_backend": self.active_backend,
            "finetuned_adapter_exists": os.path.exists(ADAPTER_DIR),
            "finetuned_worker_ready": worker_ready,
            "ollama_ready": ollama_ok,
            "ollama_model": self.ollama_model,
            "last_error": self.last_error,
        }


# Singleton service instance
llm_service = LLMService()
