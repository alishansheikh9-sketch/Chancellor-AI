"""
models/llm_service.py
Hardened Unified Model & Lifecycle Service for Chancellor AI (Phase 11).

Responsibilities:
  - Controlled LoRA worker startup/shutdown/restart with threading lock (no duplicates)
  - PID file awareness (avoids spawning orphan workers across backend restarts)
  - Startup & inference timeouts with strict response validation
  - Crash detection & bounded recovery attempts
  - GPU memory pre-flight check via models/gpu_monitor.py
  - Safe fallback to Ollama (qwen3:4b) without leaking secrets or internal paths
"""

import datetime
import json
import logging
import os
import subprocess
import threading
import time
import urllib.error
import urllib.request
from typing import Dict, List, Optional

import ollama
from models.gpu_monitor import get_gpu_telemetry, has_sufficient_vram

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
ADAPTER_CONFIG = os.path.join(ADAPTER_DIR, "adapter_config.json")
PID_FILE = os.path.join(ROOT_DIR, "models", ".lora_worker.pid")


def _utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _pid_is_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


class LLMService:
    def __init__(self):
        self.backend_mode = os.getenv("MODEL_BACKEND", "auto").lower()
        self.worker_url = os.getenv("LORA_WORKER_URL", "http://127.0.0.1:11435").rstrip("/")
        self.ollama_model = os.getenv("OLLAMA_MODEL", "qwen3:4b")
        self.timeout_sec = int(os.getenv("LLM_TIMEOUT_SEC", "60"))
        self.startup_timeout_sec = int(os.getenv("LORA_STARTUP_TIMEOUT_SEC", "45"))
        self.min_free_vram_mb = int(os.getenv("MIN_FREE_VRAM_MB", "3500"))
        self.max_recovery_attempts = int(os.getenv("MAX_RECOVERY_ATTEMPTS", "1"))
        self.allow_fallback = os.getenv("ALLOW_FALLBACK", "1") == "1"
        self.max_concurrent = max(1, int(os.getenv("LLM_MAX_CONCURRENT", "1")))
        self.queue_timeout_sec = int(os.getenv("LLM_QUEUE_TIMEOUT_SEC", "90"))
        self.cloud_api_key = os.getenv("CLOUD_LLM_API_KEY", "").strip()
        self.cloud_base_url = os.getenv(
            "CLOUD_LLM_BASE_URL",
            "https://api.groq.com/openai/v1/chat/completions",
        ).strip()
        self.cloud_model = os.getenv("CLOUD_LLM_MODEL", "llama-3.1-8b-instant").strip()

        self._start_lock = threading.Lock()
        self._infer_semaphore = threading.Semaphore(self.max_concurrent)
        self._worker_proc: Optional[subprocess.Popen] = None

        self.active_backend: str = "uninitialized"
        self.fallback_active: bool = False
        self.last_successful_inference: Optional[str] = None
        self.last_inference_latency_s: Optional[float] = None
        self.last_error: Optional[str] = None
        self.last_error_at: Optional[str] = None
        self.recovery_attempts: int = 0
        self.total_requests: int = 0
        self.total_errors: int = 0

    def _record_error(self, message: str):
        self.last_error = message
        self.last_error_at = _utc_now()
        self.total_errors += 1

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

    def get_worker_health(self, timeout: int = 2) -> Optional[dict]:
        try:
            data = self._http_json(f"{self.worker_url}/health", timeout=timeout)
            return data if isinstance(data, dict) else None
        except Exception:
            return None

    def is_finetuned_worker_ready(self) -> bool:
        health = self.get_worker_health(timeout=2)
        return bool(health and health.get("status") == "ok")

    def _existing_pid_alive(self) -> Optional[int]:
        if not os.path.exists(PID_FILE):
            return None
        try:
            pid = int(open(PID_FILE, "r", encoding="utf-8").read().strip())
            if _pid_is_alive(pid):
                return pid
        except Exception:
            pass
        return None

    def is_ollama_ready(self) -> bool:
        try:
            ollama.list()
            return True
        except Exception:
            return False

    def ensure_finetuned_worker(self, startup_timeout: Optional[int] = None) -> bool:
        """
        Thread-safe worker startup. Prevents duplicate processes even under concurrent calls.
        Reuses an already-running healthy worker across backend restarts.
        """
        if self.is_finetuned_worker_ready():
            return True

        with self._start_lock:
            # Re-check inside lock to prevent duplicate launches
            if self.is_finetuned_worker_ready():
                return True

            if not os.path.exists(VENV_PYTHON):
                self._record_error("Fine-tuning Python environment is unavailable.")
                return False
            if not os.path.exists(ADAPTER_DIR):
                self._record_error("Fine-tuned LoRA adapter is missing.")
                return False
            if not os.path.exists(WORKER_SCRIPT):
                self._record_error("LoRA worker script is missing.")
                return False

            existing_pid = self._existing_pid_alive()
            if existing_pid is None and (self._worker_proc is None or self._worker_proc.poll() is not None):
                # Pre-flight GPU VRAM check (never kills unrelated GPU processes)
                vram_ok, gpu = has_sufficient_vram(self.min_free_vram_mb)
                if not vram_ok:
                    free_mb = gpu.get("free_mb") if gpu else None
                    self._record_error(
                        f"Insufficient free GPU VRAM for LoRA worker (free={free_mb} MB, required={self.min_free_vram_mb} MB)."
                    )
                    logger.warning(self.last_error)
                    return False

                logger.info("Starting fine-tuned LoRA inference worker...")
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
            elif existing_pid is not None:
                logger.info(f"Reusing existing LoRA worker process (PID {existing_pid}); waiting for readiness...")

            deadline = time.time() + (startup_timeout or self.startup_timeout_sec)
            while time.time() < deadline:
                if self.is_finetuned_worker_ready():
                    logger.info("Fine-tuned LoRA worker is ready.")
                    return True
                if self._worker_proc is not None and self._worker_proc.poll() is not None:
                    self._record_error(f"LoRA worker exited early (code {self._worker_proc.returncode}).")
                    return False
                time.sleep(1.0)

            self._record_error("LoRA worker startup timed out.")
            return False

    def stop_worker(self, timeout: int = 10) -> bool:
        """Gracefully stop the managed LoRA worker via POST /shutdown."""
        try:
            self._http_json(f"{self.worker_url}/shutdown", payload={}, timeout=3)
        except Exception:
            pass

        deadline = time.time() + timeout
        while time.time() < deadline:
            if not self.is_finetuned_worker_ready():
                if self._worker_proc is not None and self._worker_proc.poll() is None:
                    try:
                        self._worker_proc.terminate()
                        self._worker_proc.wait(timeout=3)
                    except Exception:
                        pass
                self._worker_proc = None
                return True
            time.sleep(0.5)

        if self._worker_proc is not None and self._worker_proc.poll() is None:
            try:
                self._worker_proc.kill()
            except Exception:
                pass
            self._worker_proc = None
        return not self.is_finetuned_worker_ready()

    def restart_worker(self) -> bool:
        """Controlled graceful restart of the LoRA worker."""
        logger.info("Restarting fine-tuned LoRA worker...")
        self.stop_worker()
        time.sleep(1.0)
        return self.ensure_finetuned_worker()

    def _generate_finetuned(self, messages: List[Dict[str, str]], temperature: float, max_tokens: int) -> dict:
        if not self.ensure_finetuned_worker():
            raise RuntimeError(self.last_error or "Fine-tuned worker unavailable")

        attempts = 0
        while True:
            try:
                res = self._http_json(
                    f"{self.worker_url}/generate",
                    payload={
                        "messages": messages,
                        "temperature": temperature,
                        "max_new_tokens": max_tokens,
                    },
                    timeout=self.timeout_sec,
                )
                content = res.get("content") if isinstance(res, dict) else None
                if not isinstance(content, str) or not content.strip():
                    raise ValueError("Worker returned empty or invalid response payload.")

                self.active_backend = "finetuned"
                self.fallback_active = False
                self.last_successful_inference = _utc_now()
                self.last_inference_latency_s = res.get("latency_s")
                self.last_error = None
                return {
                    "content": content.strip(),
                    "model": res.get("model", "chancellor-qwen3-4b-lora"),
                    "backend": "finetuned",
                    "latency_s": res.get("latency_s"),
                }
            except urllib.error.HTTPError as e:
                if e.code == 507:
                    raise RuntimeError("LoRA worker reported CUDA out of memory.") from e
                raise RuntimeError(f"LoRA worker HTTP error ({e.code}).") from e
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                attempts += 1
                if attempts <= self.max_recovery_attempts and not isinstance(e, TimeoutError):
                    self.recovery_attempts += 1
                    logger.warning(f"LoRA worker connection failed ({type(e).__name__}); attempting recovery #{self.recovery_attempts}...")
                    if self.restart_worker():
                        continue
                raise RuntimeError(f"LoRA worker unavailable ({type(e).__name__}).") from e

    def _generate_ollama(self, messages: List[Dict[str, str]], temperature: float) -> dict:
        t0 = time.time()
        try:
            response = ollama.chat(
                model=self.ollama_model,
                messages=messages,
                options={"temperature": temperature},
            )
        except Exception as e:
            raise RuntimeError(f"Ollama inference failed ({type(e).__name__}).") from e

        content = response.get("message", {}).get("content", "")
        if not isinstance(content, str) or not content.strip():
            raise RuntimeError("Ollama returned an empty response.")

        latency = round(time.time() - t0, 2)
        self.active_backend = "ollama"
        self.last_successful_inference = _utc_now()
        self.last_inference_latency_s = latency
        return {
            "content": content.strip(),
            "model": self.ollama_model,
            "backend": "ollama",
            "latency_s": latency,
        }

    def _generate_cloud_api(self, messages: List[Dict[str, str]], temperature: float, max_tokens: int) -> dict:
        if not self.cloud_api_key:
            raise RuntimeError("CLOUD_LLM_API_KEY is not configured.")
        t0 = time.time()
        payload = {
            "model": self.cloud_model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        req = urllib.request.Request(
            self.cloud_base_url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.cloud_api_key}",
                "User-Agent": "ChancellorAI/1.0",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_sec) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"Cloud LLM HTTP error ({e.code}).") from e
        except Exception as e:
            raise RuntimeError(f"Cloud LLM request failed ({type(e).__name__}).") from e

        choices = data.get("choices") or []
        content = ""
        if choices and isinstance(choices[0], dict):
            content = (choices[0].get("message") or {}).get("content", "")
        if not isinstance(content, str) or not content.strip():
            raise RuntimeError("Cloud LLM returned an empty response.")

        latency = round(time.time() - t0, 2)
        self.active_backend = "cloud"
        self.last_successful_inference = _utc_now()
        self.last_inference_latency_s = latency
        self.last_error = None
        return {
            "content": content.strip(),
            "model": self.cloud_model,
            "backend": "cloud",
            "latency_s": latency,
        }

    def generate(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.1,
        max_tokens: int = 240,
        backend_override: Optional[str] = None,
    ) -> dict:
        self.total_requests += 1
        mode = (backend_override or self.backend_mode).lower()

        acquired = self._infer_semaphore.acquire(timeout=self.queue_timeout_sec)
        if not acquired:
            msg = f"LLM inference queue busy (waited {self.queue_timeout_sec}s)."
            self._record_error(msg)
            raise TimeoutError(msg)

        try:
            if mode == "ollama":
                self.fallback_active = False
                try:
                    return self._generate_ollama(messages, temperature)
                except Exception as e:
                    self._record_error(str(e))
                    raise

            if mode == "cloud":
                self.fallback_active = False
                try:
                    return self._generate_cloud_api(messages, temperature, max_tokens)
                except Exception as e:
                    self._record_error(str(e))
                    raise

            if mode in ("finetuned", "auto"):
                try:
                    return self._generate_finetuned(messages, temperature, max_tokens)
                except Exception as e:
                    self._record_error(str(e))
                    logger.warning(f"Fine-tuned backend failed ({e}).")
                    if not self.allow_fallback:
                        raise
                    logger.info(f"Falling back to Ollama ({self.ollama_model}).")
                    try:
                        res = self._generate_ollama(messages, temperature)
                        self.fallback_active = True
                        return res
                    except Exception as oe:
                        if self.cloud_api_key:
                            logger.info(f"Falling back to Cloud LLM ({self.cloud_model}).")
                            try:
                                res = self._generate_cloud_api(messages, temperature, max_tokens)
                                self.fallback_active = True
                                return res
                            except Exception as ce:
                                self._record_error(f"All backends failed: {ce}")
                                raise RuntimeError("Fine-tuned, Ollama, and Cloud LLM backends are unavailable.") from ce
                        self._record_error(f"Primary and fallback failed: {oe}")
                        raise RuntimeError("Both fine-tuned model and Ollama fallback are unavailable.") from oe

            raise ValueError(f"Unsupported MODEL_BACKEND: {mode}")
        finally:
            self._infer_semaphore.release()

    def get_status(self) -> dict:
        """Return sanitized runtime model status (no secrets or private filesystem paths)."""
        worker_health = self.get_worker_health(timeout=2)
        worker_ready = bool(worker_health and worker_health.get("status") == "ok")
        ollama_ok = self.is_ollama_ready()
        gpu = get_gpu_telemetry()

        if worker_ready:
            active_model = "chancellor-qwen3-4b-lora"
            ready = True
        elif ollama_ok and self.allow_fallback:
            active_model = self.ollama_model
            ready = True
        elif self.cloud_api_key and (self.backend_mode == "cloud" or self.allow_fallback):
            active_model = self.cloud_model
            ready = True
        else:
            active_model = None
            ready = False

        return {
            "configured_backend": self.backend_mode,
            "active_backend": self.active_backend,
            "active_model": active_model,
            "model_ready": ready,
            "fallback_enabled": self.allow_fallback,
            "fallback_active": self.fallback_active,
            "lora_worker": {
                "status": worker_health.get("status") if worker_health else "offline",
                "ready": worker_ready,
                "vram_allocated_gb": worker_health.get("vram_allocated_gb") if worker_health else None,
                "requests_served": worker_health.get("requests_served") if worker_health else 0,
                "errors_count": worker_health.get("errors_count") if worker_health else 0,
            },
            "ollama": {
                "available": ollama_ok,
                "model": self.ollama_model,
            },
            "gpu": {
                "available": gpu.get("available"),
                "name": gpu.get("name"),
                "total_mb": gpu.get("total_mb"),
                "used_mb": gpu.get("used_mb"),
                "free_mb": gpu.get("free_mb"),
            },
            "metrics": {
                "total_requests": self.total_requests,
                "total_errors": self.total_errors,
                "recovery_attempts": self.recovery_attempts,
                "last_successful_inference": self.last_successful_inference,
                "last_inference_latency_s": self.last_inference_latency_s,
                "last_error": self.last_error,
                "last_error_at": self.last_error_at,
            },
        }

    def get_info(self) -> dict:
        """Return verified model architecture and configuration metadata."""
        adapter_meta = {}
        if os.path.exists(ADAPTER_CONFIG):
            try:
                cfg = json.load(open(ADAPTER_CONFIG, "r", encoding="utf-8"))
                adapter_meta = {
                    "peft_type": cfg.get("peft_type"),
                    "base_model_name": cfg.get("base_model_name_or_path"),
                    "lora_r": cfg.get("r"),
                    "lora_alpha": cfg.get("lora_alpha"),
                    "target_modules": cfg.get("target_modules"),
                }
            except Exception:
                pass

        gpu = get_gpu_telemetry()
        return {
            "model_name": "chancellor-qwen3-4b-lora",
            "architecture": "Qwen3ForCausalLM",
            "fine_tuned": os.path.exists(ADAPTER_CONFIG),
            "backend_type": "unsloth-lora-worker (with ollama fallback)",
            "quantization": "4-bit NF4 (bitsandbytes)",
            "device": gpu.get("name") if gpu.get("available") else "cpu / fallback",
            "adapter_config": adapter_meta,
            "runtime_config": {
                "configured_backend": self.backend_mode,
                "timeout_sec": self.timeout_sec,
                "startup_timeout_sec": self.startup_timeout_sec,
                "min_free_vram_mb": self.min_free_vram_mb,
                "max_recovery_attempts": self.max_recovery_attempts,
                "allow_fallback": self.allow_fallback,
            },
            "fallback_model": {
                "backend": "ollama",
                "model_name": self.ollama_model,
                "quantization": "Q4_K_M (GGUF via Ollama)",
            },
        }


# Singleton service instance
llm_service = LLMService()
