"""
backend/main.py
Chancellor AI — FastAPI Application Entry Point (Phase 5)

Routes:
  GET  /              -> health check
  POST /chat          -> ask Chancellor AI (RAG + Qwen3-4B)
  GET  /inventory     -> list products (filterable)
  GET  /inventory/{id}-> single product
  PUT  /inventory/stock -> update stock (staff)
  POST /inventory/sale  -> record a sale (staff)
  POST /imei/check    -> IMEI lookup (staff, requires X-API-Key)

Run:
  uvicorn backend.main:app --reload --port 8000

Docs:
  http://localhost:8000/docs   (Swagger UI)
  http://localhost:8000/redoc  (ReDoc)
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from backend.database import engine, get_db, SessionLocal
from backend.models import Base
from backend.routes import chat, inventory, imei
from backend.schemas import HealthResponse

# ── Create all tables on startup ──────────────────────────────────────────────
Base.metadata.create_all(bind=engine)

# ── App ───────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="Chancellor AI — Backend API",
    description=(
        "REST API for Chancellor Electronics, Saddar Mobile Market Karachi. "
        "Powered by RAG (ChromaDB + Sentence Transformers) and Qwen3-4B via Ollama."
    ),
    version="1.0.0",
)

# Allow React frontend (Phase 7) to call this API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ───────────────────────────────────────────────────────────────────
app.include_router(chat.router)
app.include_router(inventory.router)
app.include_router(imei.router)


# ── Health Check ──────────────────────────────────────────────────────────────
@app.get("/", response_model=HealthResponse, tags=["Health"], summary="API health check")
def health():
    db = SessionLocal()
    try:
        db.execute(text("SELECT 1"))
        db_status = "connected"
    except Exception as e:
        db_status = f"error: {e}"
    finally:
        db.close()

    from backend.models import Product
    db2 = SessionLocal()
    try:
        count = db2.query(Product).count()
    finally:
        db2.close()

    return HealthResponse(status="ok", version="1.0.0", database=db_status, products=count)
