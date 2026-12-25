"""
backend/routes/system.py
Phase 11 — Deployment Health & Model Observability Endpoints:
  GET /health        -> app, DB & ChromaDB health (healthy | degraded | unavailable; zero model loading)
  GET /model/status  -> live inference backend status, GPU VRAM, fallback & metrics
  GET /model/info    -> verified model architecture, adapter config & runtime parameters
"""

import datetime
import os
from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text
import chromadb

from backend.database import SessionLocal
from backend.models import Product
from models.llm_service import llm_service

router = APIRouter(tags=["System & Model"])

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CHROMA_PATH = os.getenv("CHROMA_DB_PATH", os.path.join(ROOT_DIR, "chroma_db"))
APP_VERSION = "1.1.0"


@router.get("/health", summary="Application, database & vector store health check")
def health():
    """
    Lightweight health check — never loads SentenceTransformer or LLM weights.
    Distinguishes: healthy | degraded | unavailable.
    """
    ts = datetime.datetime.now(datetime.timezone.utc).isoformat()

    # 1. SQLite check
    db_ok = False
    product_count = 0
    db_err = None
    db = SessionLocal()
    try:
        db.execute(text("SELECT 1"))
        product_count = db.query(Product).count()
        db_ok = True
    except Exception as e:
        db_err = type(e).__name__
    finally:
        db.close()

    # 2. ChromaDB check (persistent metadata only; no embedding model loaded)
    chroma_ok = False
    chroma_count = 0
    chroma_err = None
    try:
        client = chromadb.PersistentClient(path=CHROMA_PATH)
        col = client.get_collection(name="products")
        chroma_count = col.count()
        chroma_ok = True
    except Exception as e:
        chroma_err = type(e).__name__

    # 3. Compute overall status
    if db_ok and chroma_ok:
        app_status = "healthy"
        http_code = 200
    elif db_ok or chroma_ok:
        app_status = "degraded"
        http_code = 200
    else:
        app_status = "unavailable"
        http_code = 503

    payload = {
        "status": app_status,
        "backend": "ok",
        "version": APP_VERSION,
        "timestamp": ts,
        "database": {
            "connected": db_ok,
            "products_count": product_count,
            "error": db_err,
        },
        "chromadb": {
            "connected": chroma_ok,
            "documents_count": chroma_count,
            "error": chroma_err,
        },
        # Explicitly do NOT claim model is ready here without checking /model/status
        "model_loaded_by_health": False,
    }
    return JSONResponse(status_code=http_code, content=payload)


@router.get("/model/status", summary="Live model & inference worker status")
def model_status():
    """Return sanitized runtime model status, GPU memory, fallback status, and inference metrics."""
    return llm_service.get_status()


@router.get("/model/info", summary="Verified model architecture & configuration info")
def model_info():
    """Return verified fine-tuned model, adapter config, quantization, and fallback info."""
    return llm_service.get_info()
