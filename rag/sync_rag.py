"""
rag/sync_rag.py
SQLite-to-ChromaDB Synchronization Engine (Phase 10 Part 5).

SQLite (`chancellor.db`) is the single source of truth.
- Syncs product text embeddings (brand, model, category, variant, specs, notes)
  into ChromaDB without relying on stale prices or stock inside embeddings.
- Supports incremental sync (upsert new/updated + delete removed) and full rebuild.
- Can be called from CLI or imported by backend CRUD routes.

Usage:
    python rag/sync_rag.py              # Incremental sync from SQLite
    python rag/sync_rag.py --rebuild    # Full rebuild from SQLite
"""

import argparse
import logging
import os
import sys

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import chromadb
from sentence_transformers import SentenceTransformer
from backend.database import SessionLocal
from backend.models import Product

logger = logging.getLogger("chancellor.rag_sync")
if not logger.handlers:
    h = logging.StreamHandler()
    h.setFormatter(logging.Formatter("[%(name)s] %(levelname)s: %(message)s"))
    logger.addHandler(h)
    logger.setLevel(logging.INFO)

CHROMA_PATH = os.getenv("CHROMA_DB_PATH", os.path.join(ROOT_DIR, "chroma_db"))
EMBED_MODEL_NAME = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
COLLECTION_NAME = "products"

_embedder = None


def get_embedder() -> SentenceTransformer:
    global _embedder
    if _embedder is None:
        _embedder = SentenceTransformer(EMBED_MODEL_NAME)
    return _embedder


def get_collection():
    client = chromadb.PersistentClient(path=CHROMA_PATH)
    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )


def build_embedding_document(p: Product) -> str:
    """
    Build semantic document text for ChromaDB.
    Volatile price & stock are always fetched live from SQLite at query time.
    """
    lines = [
        f"Product: {p.brand} {p.model}",
        f"Brand: {p.brand}",
        f"Model: {p.model}",
        f"Category: {p.category}",
        f"Variant / Storage: {p.variant or 'Standard'}",
        f"Color: {p.color or 'N/A'}",
        f"Condition: {p.condition or 'N/A'}",
    ]
    if p.battery_health and p.battery_health != "N/A":
        lines.append(f"Battery Health: {p.battery_health}")
    if p.pta_status and p.pta_status != "N/A":
        lines.append(f"PTA Approval Status: {p.pta_status}")
    lines.extend([
        f"Warranty: {p.warranty or 'N/A'}",
        f"Box & Accessories: {p.box_accessories or 'N/A'}",
        f"Notes: {p.notes or ''}",
    ])
    return "\n".join(lines)


def build_metadata(p: Product) -> dict:
    return {
        "product_id": int(p.id),
        "category": p.category or "",
        "brand": p.brand or "",
        "model": p.model or "",
        "variant": p.variant or "",
        "condition": p.condition or "",
        "pta_status": p.pta_status or "N/A",
        "price": float(p.price) if p.price is not None else 0.0,
        "stock": int(p.stock) if p.stock is not None else 0,
    }


def sync_product(product_id: int) -> bool:
    """Incrementally upsert a single product from SQLite into ChromaDB."""
    db = SessionLocal()
    try:
        p = db.query(Product).filter(Product.id == product_id).first()
        col = get_collection()
        if not p:
            col.delete(ids=[str(product_id)])
            logger.info(f"Removed deleted product ID {product_id} from ChromaDB.")
            return True

        doc = build_embedding_document(p)
        meta = build_metadata(p)
        emb = get_embedder().encode([doc]).tolist()
        col.upsert(ids=[str(p.id)], documents=[doc], embeddings=emb, metadatas=[meta])
        logger.info(f"Upserted product ID {p.id} ({p.brand} {p.model}) into ChromaDB.")
        return True
    except Exception as e:
        logger.error(f"Failed syncing product ID {product_id}: {e}")
        return False
    finally:
        db.close()


def delete_product_from_rag(product_id: int) -> bool:
    """Delete a product from ChromaDB by ID."""
    try:
        col = get_collection()
        col.delete(ids=[str(product_id)])
        logger.info(f"Deleted product ID {product_id} from ChromaDB.")
        return True
    except Exception as e:
        logger.error(f"Failed deleting product ID {product_id} from ChromaDB: {e}")
        return False


def sync_all(full_rebuild: bool = False) -> dict:
    """
    Synchronize all SQLite products into ChromaDB.
    - Incremental mode (default): upserts all current SQLite products and removes stale IDs.
    - Full rebuild mode: recreates the collection cleanly from SQLite.
    """
    db = SessionLocal()
    try:
        products = db.query(Product).order_by(Product.id).all()
        client = chromadb.PersistentClient(path=CHROMA_PATH)

        if full_rebuild:
            try:
                client.delete_collection(COLLECTION_NAME)
            except Exception:
                pass
            col = client.create_collection(name=COLLECTION_NAME, metadata={"hnsw:space": "cosine"})
        else:
            col = get_collection()

        sqlite_ids = {str(p.id) for p in products}
        existing_ids = set(col.get().get("ids", []))
        stale_ids = list(existing_ids - sqlite_ids)
        if stale_ids:
            col.delete(ids=stale_ids)
            logger.info(f"Removed {len(stale_ids)} stale product ID(s) from ChromaDB: {stale_ids}")

        if products:
            ids = [str(p.id) for p in products]
            docs = [build_embedding_document(p) for p in products]
            metas = [build_metadata(p) for p in products]
            embs = get_embedder().encode(docs).tolist()
            col.upsert(ids=ids, documents=docs, embeddings=embs, metadatas=metas)

        summary = {
            "mode": "full_rebuild" if full_rebuild else "incremental",
            "sqlite_count": len(products),
            "chroma_count": col.count(),
            "stale_removed": len(stale_ids),
        }
        logger.info(f"Sync complete: {summary}")
        return summary
    except Exception as e:
        logger.error(f"Synchronization error: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Sync SQLite products to ChromaDB")
    parser.add_argument("--rebuild", action="store_true", help="Rebuild ChromaDB collection from SQLite")
    args = parser.parse_args()
    print(sync_all(full_rebuild=args.rebuild))
