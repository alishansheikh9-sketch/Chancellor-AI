"""
backend/routes/chat.py
POST /chat  — customer query answered by Chancellor AI (Phase 10: RAG + Fine-Tuned Qwen3-4B + Live SQLite).
Note: LangGraph agent integration remains deferred until Phase 15.
"""

import logging
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from fastapi import APIRouter, HTTPException
from backend.schemas import ChatRequest, ChatResponse
from models.llm_service import llm_service

logger = logging.getLogger("chancellor.api.chat")
router = APIRouter(prefix="/chat", tags=["Chat"])


@router.post("", response_model=ChatResponse, summary="Ask Chancellor AI a product question")
def chat(request: ChatRequest):
    """
    Send a customer query. Chancellor AI retrieves relevant candidates via ChromaDB,
    grounds them with live SQLite prices/stock, and generates a clean plain-text response
    using the fine-tuned Qwen3-4B model (with Ollama qwen3:4b fallback).
    """
    q = (request.question or "").strip()
    if not q:
        raise HTTPException(status_code=400, detail="Question cannot be empty.")

    try:
        from chat_rag import ask_chancellor_ai

        answer = ask_chancellor_ai(q, for_terminal=False)
        status = llm_service.get_status()
        backend_label = (
            "Chancellor AI (Fine-Tuned Qwen3-4B LoRA + Live SQLite RAG)"
            if status.get("active_backend") == "finetuned"
            else f"Chancellor AI (Ollama {status.get('ollama_model', 'qwen3:4b')} + Live SQLite RAG)"
        )
        return ChatResponse(question=q, answer=answer, source=backend_label)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Chat API error: {e}")
        raise HTTPException(status_code=503, detail="AI service is temporarily unavailable.")
