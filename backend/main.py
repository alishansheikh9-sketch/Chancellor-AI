"""
backend/main.py
Chancellor AI — FastAPI Application Entry Point (Phase 12)

Routes:
  GET  /                  -> legacy health check
  GET  /health            -> full app/DB/ChromaDB health
  GET  /model/status      -> live model, worker, GPU & fallback status
  GET  /model/info        -> verified model metadata
  POST /chat              -> Phase 10 RAG + Fine-Tuned Qwen3-4B (LangGraph remains Phase 15)
  POST /auth/*            -> JWT auth, profile, password change, ADMIN registration
  *    /inventory/*       -> Product CRUD, atomic stock, atomic sales
  *    /imei/*            -> Protected IMEI register/check/history
  GET/POST /sales, /exchanges -> Sales history & device exchange/returns
  *    /admin/*           -> Audit logs, DB backup, dealer ledger readiness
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

from backend.database import SessionLocal, engine
from backend.migrations import run_migrations
from backend.models import Product
from backend.routes import admin, agent, auth, chat, imei, inventory, sales, system
from backend.schemas import HealthResponse
from models.llm_service import llm_service

# Safe idempotent schema creation / column migration on startup
run_migrations(engine)


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    if os.getenv("STOP_WORKER_ON_BACKEND_EXIT", "0") == "1":
        llm_service.stop_worker()


app = FastAPI(
    title="Chancellor AI — Backend API",
    description=(
        "REST API for Chancellor Electronics, Saddar Mobile Market Karachi. "
        "Powered by Fine-Tuned Qwen3-4B LoRA, Live SQLite RAG (ChromaDB), "
        "bcrypt/JWT RBAC security, and atomic business transactions."
    ),
    version="1.2.0",
    lifespan=lifespan,
)

cors_origins = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://localhost:5173,http://127.0.0.1:5173").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in cors_origins if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(system.router)
app.include_router(auth.router)
app.include_router(chat.router)
app.include_router(inventory.router)
app.include_router(imei.router)
app.include_router(sales.router)
app.include_router(admin.router)
app.include_router(agent.router)


@app.get("/", response_model=HealthResponse, tags=["Health"], summary="Legacy API health check")
def root_health():
    db = SessionLocal()
    count = 0
    try:
        db.execute(text("SELECT 1"))
        count = db.query(Product).filter(Product.is_archived == False).count()
        db_status = "connected"
    except Exception:
        db_status = "unavailable"
    finally:
        db.close()

    return HealthResponse(status="ok" if db_status == "connected" else "degraded", version="1.2.0", database=db_status, products=count)
