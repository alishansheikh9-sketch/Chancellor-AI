"""
backend/main.py
Chancellor AI — FastAPI Application Entry Point (Phase 11)

Routes:
  GET  /                -> legacy health check (React frontend compatibility)
  GET  /health          -> full app/DB/ChromaDB health (healthy | degraded | unavailable)
  GET  /model/status    -> live model, worker, GPU & fallback status
  GET  /model/info      -> verified model architecture & configuration
  POST /chat            -> ask Chancellor AI (Phase 10 RAG + Fine-Tuned Qwen3-4B)
  GET  /inventory       -> list products (filterable)
  GET  /inventory/{id}  -> single product
  PUT  /inventory/stock -> update stock (staff)
  POST /inventory/sale  -> record a sale (staff)
  POST /imei/check      -> IMEI lookup (staff, requires X-API-Key)

Note: LangGraph agent integration remains Phase 15.
"""

from contextlib import asynccontextmanager
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from backend.database import engine, SessionLocal
from backend.models import Base, Product
from backend.routes import chat, inventory, imei, system
from backend.schemas import HealthResponse
from models.llm_service import llm_service

# ── Create all tables on startup ──────────────────────────────────────────────
Base.metadata.create_all(bind=engine)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: do NOT force-load LLM on boot if health endpoints are hit first.
    yield
    # Shutdown: optionally stop managed LoRA worker if explicitly configured
    if os.getenv("STOP_WORKER_ON_BACKEND_EXIT", "0") == "1":
        llm_service.stop_worker()


# ── App ───────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="Chancellor AI — Backend API",
    description=(
        "REST API for Chancellor Electronics, Saddar Mobile Market Karachi. "
        "Powered by Fine-Tuned Qwen3-4B LoRA, Live SQLite RAG (ChromaDB), "
        "and Ollama qwen3:4b fallback."
    ),
    version="1.1.0",
    lifespan=lifespan,
)

# Allow React frontend to call this API
cors_origins = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://localhost:5173").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in cors_origins if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ───────────────────────────────────────────────────────────────────
app.include_router(system.router)
app.include_router(chat.router)
app.include_router(inventory.router)
app.include_router(imei.router)


# ── Legacy Health Check (kept for existing React frontend) ────────────────────
@app.get("/", response_model=HealthResponse, tags=["Health"], summary="Legacy API health check")
def root_health():
    db = SessionLocal()
    count = 0
    try:
        db.execute(text("SELECT 1"))
        count = db.query(Product).count()
        db_status = "connected"
    except Exception:
        db_status = "unavailable"
    finally:
        db.close()

    return HealthResponse(status="ok" if db_status == "connected" else "degraded", version="1.1.0", database=db_status, products=count)
