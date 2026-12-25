import os
import sys
import re

# Ensure offline Hugging Face loading & UTF-8 terminal output on Windows
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import csv
import chromadb
import ollama
from sentence_transformers import SentenceTransformer

# ANSI Escape codes for bold text
BOLD = "\033[1m"
RESET = "\033[0m"

# Cosine distance threshold: matches with distance <= 0.60 are accepted
RELEVANCE_THRESHOLD = 0.60
MODEL_NAME = "qwen3:4b"

print("Loading embedding model ('all-MiniLM-L6-v2')...")
embedder = SentenceTransformer("all-MiniLM-L6-v2")

client = chromadb.PersistentClient(path="./chroma_db")
collection = client.get_collection(name="products")

def format_for_terminal(text: str) -> str:
    """
    Renders text with clean ANSI bold formatting:
    - Strips all Rich/BBCode markup tags: [bold], [/bold], [b], [/b], [red], etc.
    - Converts markdown **bold** into ANSI bold escape codes.
    - Strips any stray asterisks (*).
    - Strips <think>...</think> blocks (Qwen3 chain-of-thought).
    """
    # Remove <think>...</think> blocks (may appear in Qwen3 output)
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
    # Remove all BBCode/Rich markup tags like [bold], [/bold], [b], [red], etc.
    text = re.sub(r"\[/?[a-zA-Z][^\]]*\]", "", text)
    # Convert **markdown bold** to ANSI bold
    text = re.sub(r"\*\*(.*?)\*\*", rf"{BOLD}\1{RESET}", text)
    # Strip any remaining stray asterisks
    text = text.replace("*", "")
    return text.strip()

def search_relevant_products(query: str, n_results: int = 4, threshold: float = RELEVANCE_THRESHOLD):
    """Semantic vector search against ChromaDB filtered by relevance threshold."""
    query_emb = embedder.encode([query]).tolist()
    
    total_items = collection.count()
    if total_items == 0:
        return []

    results = collection.query(
        query_embeddings=query_emb,
        n_results=min(n_results, total_items)
    )

    relevant = []
    if results and results.get("documents"):
        docs = results["documents"][0]
        distances = results["distances"][0]
        metadatas = results["metadatas"][0]

        for doc, dist, meta in zip(docs, distances, metadatas):
            if dist <= threshold:
                relevant.append({
                    "document": doc,
                    "distance": round(dist, 4),
                    "metadata": meta
                })
    return relevant

def ask_chancellor_ai(question: str) -> str:
    """Process a customer query with vector retrieval and LLM generation."""
    relevant_products = search_relevant_products(question, n_results=4)

    if not relevant_products:
        fallback_msg = (
            "Sorry, we do not carry that item at Chancellor Electronics.\n\n"
            "We are a mobile & electronics shop in Saddar Karachi, specializing in:\n"
            f"  - {BOLD}Mobile Phones{RESET}: Apple iPhone (New & Used), Samsung Galaxy, Google Pixel, Xiaomi\n"
            f"  - {BOLD}Earbuds & Audio{RESET}: AirPods Pro 2, Galaxy Buds 2 Pro, Redmi Buds 6 Active\n"
            f"  - {BOLD}Smartwatches{RESET}: Apple Watch Series 9, Samsung Galaxy Watch 6\n"
            f"  - {BOLD}Chargers & Power Banks{RESET}: Samsung 25W, Apple 20W, Anker 10,000mAh\n\n"
            "Please ask about any phone model, price, battery health, or PTA status you are interested in!"
        )
        return fallback_msg

    # Combine retrieved products into a structured grounding context
    context_blocks = []
    for i, item in enumerate(relevant_products, start=1):
        context_blocks.append(f"[Product Record {i}]\n{item['document']}")
    context_str = "\n\n".join(context_blocks)

    system_prompt = (
        "You are Chancellor AI, the customer service assistant for Chancellor Electronics, "
        "a mobile and electronics shop located in Saddar Mobile Market, Karachi.\n\n"
        "Instructions:\n"
        "1. Answer the customer's question accurately, politely, and concisely using ONLY the provided shop product information.\n"
        "2. State prices clearly in Pakistani Rupees (e.g. Rs. 250,000 PKR).\n"
        "3. For mobile phones, always mention condition (New Box Pack, Used 10/10, Kit Only), PTA status (PTA Approved, Non-PTA, JV/Gevey, CPID), "
        "and Battery Health percentage if asking about used iPhones.\n"
        "4. If stock is 0 units, explicitly tell the customer that the product is currently out of stock.\n"
        "5. If the customer asks about a specific model, variant, or feature not in the records, state clearly that Chancellor Electronics does not have that model in stock.\n"
        "6. Never guess, assume, or invent prices, warranty, PTA status, or specs not provided in the data.\n"
        "7. Do not use asterisks (*), markdown symbols, or any formatting tags like [bold] or [/bold] in your response. Output plain, clean sentences only."
    )

    user_prompt = (
        f"Shop Product Information:\n"
        f"{context_str}\n\n"
        f"Customer Question: {question}"
    )

    try:
        response = ollama.chat(
            model=MODEL_NAME,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ]
        )
        raw = response["message"]["content"]
        return format_for_terminal(raw)
    except Exception as e:
        return f"[Error connecting to Ollama: {e}. Please ensure the Ollama service is running.]"

def main():
    print("=" * 65)
    print("Chancellor AI — Chancellor Electronics, Saddar Karachi")
    print(f"Inventory: {collection.count()} products | Model: Ollama ({MODEL_NAME}) + ChromaDB")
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

        raw_answer = ask_chancellor_ai(question)
        clean_answer = format_for_terminal(raw_answer)
        
        print("\nChancellor AI:")
        print(clean_answer)
        print()

if __name__ == "__main__":
    main()
