"""
backend/routes/chat.py
POST /chat  — customer query answered by Chancellor AI (RAG + LLM).
"""

import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from fastapi import APIRouter
from backend.schemas import ChatRequest, ChatResponse

router = APIRouter(prefix="/chat", tags=["Chat"])


@router.post("", response_model=ChatResponse, summary="Ask Chancellor AI a product question")
def chat(request: ChatRequest):
    """
    Send a customer query. Chancellor AI retrieves relevant products from
    ChromaDB (RAG) and generates a grounded answer using Qwen3-4B via Ollama.
    """
    from chat_rag import ask_chancellor_ai   # lazy import — Ollama not needed at startup
    answer = ask_chancellor_ai(request.question)
    return ChatResponse(question=request.question, answer=answer)
