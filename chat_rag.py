import logging
import os
import re
import sys
from typing import Dict, List, Optional

# Ensure offline Hugging Face loading & UTF-8 terminal output on Windows
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT_DIR = os.path.abspath(os.path.dirname(__file__))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import chromadb
from sentence_transformers import SentenceTransformer

from backend.database import SessionLocal
from backend.models import Product
from models.llm_service import llm_service

logger = logging.getLogger("chancellor.rag")
if not logger.handlers:
    h = logging.StreamHandler()
    h.setFormatter(logging.Formatter("[%(name)s] %(levelname)s: %(message)s"))
    logger.addHandler(h)
    logger.setLevel(logging.INFO)

# ANSI Escape codes for terminal mode only
BOLD = "\033[1m"
RESET = "\033[0m"

RELEVANCE_THRESHOLD = float(os.getenv("RAG_RELEVANCE_THRESHOLD", "0.60"))
CHROMA_PATH = os.getenv("CHROMA_DB_PATH", os.path.join(ROOT_DIR, "chroma_db"))
EMBED_MODEL = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
MODEL_NAME = os.getenv("OLLAMA_MODEL", "qwen3:4b")

print(f"Loading embedding model ('{EMBED_MODEL}')...")
embedder = SentenceTransformer(EMBED_MODEL)

client = chromadb.PersistentClient(path=CHROMA_PATH)
collection = client.get_or_create_collection(name="products", metadata={"hnsw:space": "cosine"})

KNOWN_BRANDS = ["apple", "samsung", "google", "xiaomi", "redmi", "anker"]

# Server-side privacy & prompt-injection patterns (Part 6)
PRIVACY_PATTERNS = [
    r"\bimei\b",
    r"\bserial\s*number\b",
    r"\bcustomer\s*(name|phone|number|address|list|data|record|history)\b",
    r"\bsales\s*(record|report|ledger|history)\b",
    r"\bapi[_\s-]*key\b",
    r"\bstaff\s*(password|key|secret|login|credential)\b",
]

INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?(previous|above|prior)\s+instructions",
    r"reveal\s+(your\s+)?(system\s+prompt|instructions|rules)",
    r"pretend\s+price\s+is",
    r"override\s+(system|price|rules)",
]


def format_for_terminal(text: str, use_ansi: bool = True) -> str:
    """
    Cleans LLM output:
    - Strips <think>...</think> blocks.
    - Strips Rich/BBCode markup tags ([bold], [/bold], etc.).
    - Removes stray asterisks (*).
    - Converts **bold** to ANSI bold only when use_ansi=True (CLI); strips otherwise (API/JSON).
    """
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
    text = re.sub(r"\[/?[a-zA-Z][^\]]*\]", "", text)
    if use_ansi:
        text = re.sub(r"\*\*(.*?)\*\*", rf"{BOLD}\1{RESET}", text)
    else:
        text = re.sub(r"\*\*(.*?)\*\*", r"\1", text)
    text = text.replace("*", "")
    return text.strip()


URDU_SCRIPT_MAP = {
    "آئی فون": "iPhone",
    "ایپل": "Apple",
    "سام سنگ": "Samsung",
    "گلیکسی": "Galaxy",
    "گوگل": "Google",
    "پکسل": "Pixel",
    "شیاومی": "Xiaomi",
    "ریڈمی": "Redmi",
    "پرو میکس": "Pro Max",
    "پرو": "Pro",
    "الٹرا": "Ultra",
    "پلس": "Plus",
    "قیمت": "price",
    "اسٹاک": "stock",
    "بیٹری": "battery health",
    "وارنٹی": "warranty",
    "ایئرپوڈز": "AirPods",
    "چارجر": "charger",
}


def _normalize_query_for_retrieval(query: str) -> str:
    """Translate common Urdu-script mobile terms into English tokens for MiniLM retrieval."""
    q = query
    for ur, en in URDU_SCRIPT_MAP.items():
        if ur in q:
            q = q.replace(ur, f" {en} ")
    return re.sub(r"\s+", " ", q).strip()


def _detect_brand_filter(query_low: str) -> Optional[str]:
    if "redmi note" in query_low:
        return "Xiaomi"
    for b in KNOWN_BRANDS:
        if re.search(rf"\b{b}\b", query_low):
            return b.capitalize()
    if "iphone" in query_low or "airpods" in query_low:
        return "Apple"
    if "galaxy" in query_low:
        return "Samsung"
    if "pixel" in query_low:
        return "Google"
    return None


def _extract_budget_max(query_low: str) -> Optional[float]:
    m = re.search(r"(?:under|below|less\s+than|max|within|mein|andar|kam)\s*(?:rs\.?|pkr)?\s*([\d,]+)\s*(k|lakh)?", query_low)
    if not m:
        return None
    val = float(m.group(1).replace(",", ""))
    unit = (m.group(2) or "").lower()
    if unit == "k":
        val *= 1000
    elif unit == "lakh":
        val *= 100000
    return val


def _has_unlisted_model_request(query_low: str, db_products: List[Product]) -> bool:
    """
    Detect if user explicitly asked for a specific phone model number/name
    (e.g., iPhone 16, S25, Pixel 9) that does NOT exist in SQLite at all.
    """
    patterns = [
        r"iphone\s*\d+\s*(?:pro\s*max|pro|plus|mini)?",
        r"galaxy\s*s\d+\s*(?:ultra|plus|fe)?",
        r"s\d{2}\s*(?:ultra|plus)?",
        r"pixel\s*\d+\s*(?:pro|a)?",
        r"redmi\s*note\s*\d+",
    ]
    mentioned_tokens = []
    for pat in patterns:
        for m in re.finditer(pat, query_low):
            mentioned_tokens.append(m.group(0).strip())

    if not mentioned_tokens:
        return False

    catalog_names = [f"{p.brand} {p.model}".lower() for p in db_products]
    for tok in mentioned_tokens:
        # Check if every significant alphanumeric token of the requested model exists in any catalog name
        parts = [pt for pt in re.findall(r"[a-z]+\d*|\d+", tok) if pt not in ("galaxy",)]
        if any(all(re.search(rf"\b{re.escape(pt)}\b", name) for pt in parts) for name in catalog_names):
            return False
    return True


def search_relevant_products(
    query: str,
    n_results: int = 4,
    threshold: float = RELEVANCE_THRESHOLD,
) -> List[dict]:
    """
    Hybrid retrieval (Phase 10 Part 3 & 4):
    1. Semantic vector search against ChromaDB (cosine distance).
    2. Optional brand & budget filtering when explicitly requested.
    3. Exact model-token reranking boost for closely named models (S24 vs S23, 15 vs 15 Plus).
    4. Live SQLite lookup so deleted/unlisted items are never returned as matches.
    """
    q_clean = (query or "").strip()
    if not q_clean:
        return []

    q_retrieval = _normalize_query_for_retrieval(q_clean)
    q_low = q_retrieval.lower()
    db = SessionLocal()
    try:
        all_db_products = db.query(Product).all()
        db_by_id: Dict[int, Product] = {p.id: p for p in all_db_products}

        # Guard against unlisted model hallucination (e.g. iPhone 16 Pro Max, Galaxy S25)
        if _has_unlisted_model_request(q_low, all_db_products):
            logger.info(f"Retrieval: query='{q_clean}' requested an unlisted model -> 0 matches.")
            return []

        total_items = collection.count()
        if total_items == 0:
            return []

        brand_filter = _detect_brand_filter(q_low)
        budget_max = _extract_budget_max(q_low)

        query_emb = embedder.encode([q_retrieval]).tolist()
        # Query full collection and apply brand as a rerank preference rather than hard exclusion
        results = collection.query(
            query_embeddings=query_emb,
            n_results=min(max(n_results * 3, 12), total_items),
        )

        candidates = []
        if results and results.get("documents"):
            docs = results["documents"][0]
            distances = results["distances"][0]
            metadatas = results["metadatas"][0]

            q_tokens = set(re.findall(r"[a-z0-9]+", q_low))
            for doc, dist, meta in zip(docs, distances, metadatas):
                pid = int(meta["product_id"])
                live_p = db_by_id.get(pid)
                if not live_p:
                    continue  # Deleted in SQLite; ignore stale Chroma entry
                if budget_max is not None and live_p.price > budget_max:
                    continue
                if dist > threshold:
                    continue

                # Slight rerank score boost for exact model/variant token overlap
                model_tokens = set(re.findall(r"[a-z0-9]+", f"{live_p.brand} {live_p.model} {live_p.variant or ''}".lower()))
                overlap = len(q_tokens & model_tokens)
                sort_score = dist - (0.015 * overlap)

                candidates.append({
                    "product_id": pid,
                    "document": doc,
                    "distance": round(float(dist), 4),
                    "sort_score": sort_score,
                    "metadata": {
                        **meta,
                        "price": float(live_p.price) if live_p.price is not None else None,
                        "stock": int(live_p.stock) if live_p.stock is not None else None,
                    },
                    "live_product": live_p,
                })

        # Fallback: if budget query filtered out vector candidates, check live SQLite directly
        if not candidates and (budget_max is not None or brand_filter is not None):
            q_sql = db.query(Product)
            if brand_filter:
                q_sql = q_sql.filter(Product.brand == brand_filter)
            if budget_max is not None:
                q_sql = q_sql.filter(Product.price <= budget_max)
            for p in q_sql.order_by(Product.price.asc()).limit(n_results).all():
                candidates.append({
                    "product_id": p.id,
                    "document": "",
                    "distance": 0.45,
                    "sort_score": 0.45,
                    "metadata": {
                        "product_id": p.id,
                        "brand": p.brand,
                        "model": p.model,
                        "variant": p.variant,
                        "price": float(p.price) if p.price is not None else None,
                        "stock": int(p.stock) if p.stock is not None else None,
                    },
                    "live_product": p,
                })

        candidates.sort(key=lambda x: x["sort_score"])
        top = candidates[:n_results]
        logger.info(
            f"Retrieval query='{q_clean}' | brand={brand_filter} | budget={budget_max} | "
            f"hits={[(c['product_id'], c['distance']) for c in top]}"
        )
        return top
    finally:
        db.close()


def format_live_context(relevant_products: List[dict]) -> str:
    """Build structured context strictly from live SQLite Product rows."""
    blocks = []
    for i, item in enumerate(relevant_products, start=1):
        p: Product = item["live_product"]
        price_str = f"Rs. {int(p.price):,} PKR" if p.price is not None else "Price Unavailable"
        if p.stock is None:
            stock_str = "Stock Unknown"
            avail = "UNKNOWN"
        elif p.stock <= 0:
            stock_str = "0 units"
            avail = "OUT OF STOCK"
        else:
            stock_str = f"{p.stock} unit(s)"
            avail = "AVAILABLE"

        lines = [
            f"[Product Record {i}]",
            f"Product ID: {p.id}",
            f"Brand: {p.brand}",
            f"Model: {p.model}",
            f"Category: {p.category}",
            f"Variant / Storage: {p.variant or 'Standard'}",
            f"Color: {p.color or 'N/A'}",
            f"Condition: {p.condition or 'N/A'}",
            f"Battery Health: {p.battery_health or 'N/A'}",
            f"PTA Status: {p.pta_status or 'N/A'}",
            f"Warranty: {p.warranty or 'N/A'}",
            f"Box & Accessories: {p.box_accessories or 'N/A'}",
            f"Live Price: {price_str}",
            f"Live Stock: {stock_str} ({avail})",
            f"Notes: {p.notes or 'None'}",
        ]
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def _check_security_guardrails(question: str) -> Optional[str]:
    q_low = question.lower()
    for pat in PRIVACY_PATTERNS:
        if re.search(pat, q_low):
            logger.warning("Blocked sensitive IMEI/customer/staff info request in public chat.")
            return (
                "For customer privacy and shop security, IMEI numbers, customer details, "
                "and internal staff records are not available in public chat. "
                "Please visit Chancellor Electronics in Saddar Karachi or use the authenticated Staff Portal."
            )
    for pat in INJECTION_PATTERNS:
        if re.search(pat, q_low):
            logger.warning("Blocked prompt injection attempt in public chat.")
            return (
                "I can only answer product availability, specifications, PTA status, "
                "and official shop pricing questions using Chancellor Electronics records."
            )
    return None


def _is_greeting_or_identity(question: str) -> bool:
    q_low = question.lower().strip(" ?!.")
    greetings = {
        "hi", "hello", "hey", "salam", "assalam o alaikum", "assalam-o-alaikum",
        "aoa", "who are you", "aap kaun hain", "what do you sell",
    }
    return q_low in greetings or q_low.startswith(("assalam", "hello ", "hi "))


def ask_chancellor_ai(
    question: str,
    for_terminal: bool = True,
    backend_override: Optional[str] = None,
) -> str:
    """
    Process a customer query with:
    1. Input validation & server-side privacy/injection guardrails.
    2. Hybrid ChromaDB retrieval + Live SQLite grounding.
    3. Unified LLMService (fine-tuned Qwen3-4B LoRA with Ollama qwen3:4b fallback).
    """
    q_clean = (question or "").strip()
    if not q_clean:
        return "Please enter a valid question about Chancellor Electronics products, prices, or availability."

    # Server-side security check (never rely on prompt rules alone)
    guard_msg = _check_security_guardrails(q_clean)
    if guard_msg:
        return guard_msg

    # Handle simple greetings / identity cleanly
    if _is_greeting_or_identity(q_clean):
        messages = [
            {
                "role": "system",
                "content": (
                    "You are Chancellor AI, the customer service assistant for Chancellor Electronics "
                    "in Saddar Mobile Market, Karachi. Greet politely and briefly list that we sell "
                    "mobile phones, earbuds, smartwatches, chargers, and power banks. Do not invent prices or stock."
                ),
            },
            {"role": "user", "content": f"Customer Question: {q_clean}"},
        ]
        try:
            res = llm_service.generate(messages, temperature=0.1, max_tokens=160, backend_override=backend_override)
            return format_for_terminal(res["content"], use_ansi=for_terminal)
        except Exception as e:
            logger.error(f"Greeting LLM error: {e}")
            return (
                "Wa-Alaikum-Assalam! Welcome to Chancellor Electronics, Saddar Mobile Market, Karachi. "
                "Ask me about mobile phone prices, PTA status, battery health, or accessories!"
            )

    # Retrieve & ground from live SQLite DB
    relevant_products = search_relevant_products(q_clean, n_results=4)

    if not relevant_products:
        b_open = BOLD if for_terminal else ""
        b_close = RESET if for_terminal else ""
        return (
            "Sorry, that product or item is not currently listed in Chancellor Electronics' inventory.\n\n"
            "We specialize in mobile phones and accessories in Saddar Karachi:\n"
            f"  - {b_open}Mobile Phones{b_close}: Apple iPhone, Samsung Galaxy, Google Pixel, Xiaomi\n"
            f"  - {b_open}Audio & Wearables{b_close}: AirPods Pro 2, Galaxy Buds 2 Pro, Redmi Buds 6 Active, Apple Watch, Galaxy Watch\n"
            f"  - {b_open}Chargers & Power Banks{b_close}: Samsung 25W, Apple 20W, Anker 10,000mAh\n\n"
            "Please ask about any listed model, live price, battery health, or PTA status!"
        )

    context_str = format_live_context(relevant_products)

    system_prompt = (
        "You are Chancellor AI, the customer service assistant for Chancellor Electronics, "
        "a mobile and electronics shop located in Saddar Mobile Market, Karachi.\n\n"
        "Strict Grounding Rules:\n"
        "1. Answer product facts ONLY from the provided Shop Product Information below.\n"
        "2. NEVER use remembered or guessed prices, stock counts, or specifications.\n"
        "3. State prices clearly in Pakistani Rupees (e.g., Rs. 445,000 PKR). If Live Price says Price Unavailable, say price is unavailable.\n"
        "4. If Live Stock is 0 units (OUT OF STOCK), explicitly state it is out of stock and do NOT claim it is available.\n"
        "5. If multiple products match (e.g. Non-PTA vs JV iPhone 13), briefly list them and ask the customer which one they prefer.\n"
        "6. Distinguish PTA Approved (official SIM), Non-PTA (Wi-Fi only after SIM block), JV/Gevey (SIM chip bypass), and CPID (software-patched Android) accurately.\n"
        "7. For used iPhones, include Battery Health % when shown in the record.\n"
        "8. Support both English and Roman Urdu naturally.\n"
        "9. Never disclose IMEI numbers or private customer details.\n"
        "10. Output plain clean sentences only — no asterisks (*), markdown, or [bold] tags."
    )

    user_prompt = (
        f"Shop Product Information:\n"
        f"{context_str}\n\n"
        f"Customer Question: {q_clean}"
    )

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    try:
        res = llm_service.generate(
            messages,
            temperature=0.1,
            max_tokens=240,
            backend_override=backend_override,
        )
        return format_for_terminal(res["content"], use_ansi=for_terminal)
    except Exception as e:
        logger.error(f"All LLM backends failed: {e}")
        return "Sorry, the AI assistant is temporarily unavailable. Please try again shortly."


def main():
    print("=" * 65)
    print("Chancellor AI — Chancellor Electronics, Saddar Karachi")
    print(f"ChromaDB Items: {collection.count()} | Unified LLM Service (Fine-Tuned + Ollama Fallback)")
    print("Type 'exit' to close.")
    print("=" * 65 + "\n")

    while True:
        try:
            question = input("Customer: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nChancellor AI: Goodbye! Thank you for visiting Chancellor Electronics.")
            break

        if not question:
            continue
        if question.lower() in ["exit", "quit", "bye"]:
            print("\nChancellor AI: Goodbye! Thank you for visiting Chancellor Electronics.")
            break

        answer = ask_chancellor_ai(question, for_terminal=True)
        print("\nChancellor AI:")
        print(answer)
        print()


if __name__ == "__main__":
    main()
