# Chancellor AI — Cloud / CPU Docker Image (Hugging Face Spaces, VPS, Docker Compose)
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=7860 \
    MODEL_BACKEND=cloud \
    ALLOW_FALLBACK=1 \
    DATABASE_URL=sqlite:////data/chancellor.db \
    CHROMA_DB_PATH=/data/chroma_db

WORKDIR /app

# System build tools for chromadb / bcrypt if needed
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Install CPU-only PyTorch first to keep image compact, then core requirements
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch \
    && pip install --no-cache-dir -r /dev/null 2>/dev/null || true

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Pre-download all-MiniLM-L6-v2 into image cache so runtime works offline
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2')"

COPY backend ./backend
COPY agents ./agents
COPY models ./models
COPY rag ./rag
COPY dataset ./dataset
COPY chat_rag.py .

# Persistent data directory (Hugging Face Spaces /data or Docker volume)
RUN mkdir -p /data && chmod 777 /data

EXPOSE 7860

CMD sh -c "python backend/init_production_db.py && python rag/build_rag.py && uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-7860}"
