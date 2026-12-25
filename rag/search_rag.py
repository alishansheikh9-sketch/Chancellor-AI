import os
import sys

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import chromadb
from sentence_transformers import SentenceTransformer

# Load embedding model
model = SentenceTransformer("all-MiniLM-L6-v2")

client = chromadb.PersistentClient(path="./chroma_db")
collection = client.get_collection(name="products")

# Relevancy threshold for Cosine Distance (0.0 = identical, 2.0 = opposite)
RELEVANCE_THRESHOLD = 0.60

def search_products(query: str, n_results: int = 3, threshold: float = RELEVANCE_THRESHOLD):
    query_embedding = model.encode([query]).tolist()

    total_count = collection.count()
    if total_count == 0:
        return []

    results = collection.query(
        query_embeddings=query_embedding,
        n_results=min(n_results, total_count)
    )

    matched_items = []
    
    if results and results.get("documents"):
        docs = results["documents"][0]
        distances = results["distances"][0]
        metadatas = results["metadatas"][0]
        ids = results["ids"][0]

        for doc_id, doc, dist, meta in zip(ids, docs, distances, metadatas):
            is_relevant = dist <= threshold
            matched_items.append({
                "id": doc_id,
                "document": doc,
                "distance": round(dist, 4),
                "is_relevant": is_relevant,
                "metadata": meta
            })

    return matched_items

if __name__ == "__main__":
    test_queries = [
        "What is the battery health of your used iPhone 14 Pro?",
        "Do you have any Non-PTA or JV iPhone 13 in stock?",
        "Show me Samsung phones under 50000",
        "Is the iPhone 15 Plus available right now?",
        "Do you sell original Samsung 25W Type-C charger?",
        "Do you sell microwave ovens or cars?"
    ]

    print(f"=== Testing Vector Search on Phase 2 Dataset ({collection.count()} products) ===\n")
    for q in test_queries:
        print(f"Query: '{q}'")
        matches = search_products(q, n_results=3)
        relevant_matches = [m for m in matches if m["is_relevant"]]
        
        if relevant_matches:
            for m in relevant_matches:
                meta = m["metadata"]
                batt = f" | Battery: {meta['battery_health']}" if meta['battery_health'] != "N/A" else ""
                pta = f" | PTA: {meta['pta_status']}" if meta['pta_status'] != "N/A" else ""
                print(f"  [MATCH] Dist: {m['distance']} | {meta['brand']} {meta['model']} ({meta['variant']}) | Rs. {meta['price']:,}{batt}{pta} | Stock: {meta['stock']}")
        else:
            top = matches[0] if matches else None
            top_dist = top['distance'] if top else 'N/A'
            print(f"  [NO RELEVANT MATCH] Top candidate distance was {top_dist} (exceeded threshold {RELEVANCE_THRESHOLD})")
        print()
