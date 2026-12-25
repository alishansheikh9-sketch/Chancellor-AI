"""
models/gpu_monitor.py
Standalone GPU memory telemetry helper using nvidia-smi (zero heavy imports).
Separated from chat/RAG logic so monitoring failures never break inference.
"""

import shutil
import subprocess
from typing import Optional


def get_gpu_telemetry(timeout: int = 3) -> dict:
    """Return current NVIDIA GPU info and memory telemetry safely."""
    nvidia_smi = shutil.which("nvidia-smi")
    if not nvidia_smi:
        return {
            "available": False,
            "name": None,
            "total_mb": None,
            "used_mb": None,
            "free_mb": None,
            "driver_version": None,
            "reason": "nvidia-smi not found",
        }

    try:
        proc = subprocess.run(
            [
                nvidia_smi,
                "--query-gpu=name,memory.total,memory.used,memory.free,driver_version",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        if proc.returncode != 0 or not proc.stdout.strip():
            return {
                "available": False,
                "name": None,
                "total_mb": None,
                "used_mb": None,
                "free_mb": None,
                "driver_version": None,
                "reason": "nvidia-smi query failed",
            }

        first_line = proc.stdout.strip().splitlines()[0]
        parts = [p.strip() for p in first_line.split(",")]
        if len(parts) < 5:
            return {
                "available": False,
                "name": None,
                "total_mb": None,
                "used_mb": None,
                "free_mb": None,
                "driver_version": None,
                "reason": "unexpected nvidia-smi format",
            }

        return {
            "available": True,
            "name": parts[0],
            "total_mb": int(float(parts[1])),
            "used_mb": int(float(parts[2])),
            "free_mb": int(float(parts[3])),
            "driver_version": parts[4],
            "reason": None,
        }
    except Exception as e:
        return {
            "available": False,
            "name": None,
            "total_mb": None,
            "used_mb": None,
            "free_mb": None,
            "driver_version": None,
            "reason": f"telemetry error: {type(e).__name__}",
        }


def has_sufficient_vram(min_free_mb: int = 3500) -> tuple[bool, Optional[dict]]:
    """
    Check if enough free VRAM is available before launching a new GPU worker.
    Returns (is_ok, telemetry). If telemetry is unavailable, returns (False, telemetry).
    """
    info = get_gpu_telemetry()
    if not info.get("available") or info.get("free_mb") is None:
        return False, info
    return info["free_mb"] >= min_free_mb, info
