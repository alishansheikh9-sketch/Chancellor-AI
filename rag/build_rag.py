import os
import sys

# Set offline mode for Hugging Face BEFORE importing sentence_transformers
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import csv
import chromadb
from sentence_transformers import SentenceTransformer

print("Initializing SentenceTransformer ('all-MiniLM-L6-v2')...")
model = SentenceTransformer("all-MiniLM-L6-v2")

client = chromadb.PersistentClient(path="./chroma_db")

# Delete old collection to ensure full synchronization with dataset
try:
    client.delete_collection("products")
    print("Old collection cleared.")
except Exception:
    pass

# Create collection with cosine distance metric for reliable similarity thresholding
collection = client.create_collection(
    name="products",
    metadata={"hnsw:space": "cosine"}
)

documents = []
metadatas = []
ids = []

csv_path = "dataset/products.csv"
if not os.path.exists(csv_path):
    print(f"Error: {csv_path} not found.")
    sys.exit(1)

with open(csv_path, "r", encoding="utf-8-sig") as file:
    products = list(csv.DictReader(file))

for product in products:
    # Build a comprehensive textual representation for semantic retrieval
    doc_lines = [
        f"Product: {product['brand']} {product['model']}",
        f"Brand: {product['brand']}",
        f"Model: {product['model']}",
        f"Category: {product['category']}",
        f"Variant / Storage: {product['variant']}",
        f"Color: {product['color']}",
        f"Condition: {product['condition']}",
    ]

    if product['battery_health'] != "N/A":
        doc_lines.append(f"Battery Health: {product['battery_health']}")
    
    if product['pta_status'] != "N/A":
        doc_lines.append(f"PTA Approval Status: {product['pta_status']}")

    doc_lines.extend([
        f"Warranty: {product['warranty']}",
        f"Box & Accessories: {product['box_accessories']}",
        f"Price: Rs. {int(product['price']):,} PKR",
        f"Stock Available: {product['stock']} units",
        f"Notes: {product['notes']}"
    ])

    text = "\n".join(doc_lines)

    documents.append(text)
    ids.append(str(product["product_id"]))
    metadatas.append({
        "product_id": int(product["product_id"]),
        "category": product["category"],
        "brand": product["brand"],
        "model": product["model"],
        "variant": product["variant"],
        "color": product["color"],
        "condition": product["condition"],
        "battery_health": product["battery_health"],
        "pta_status": product["pta_status"],
        "warranty": product["warranty"],
        "box_accessories": product["box_accessories"],
        "price": int(product["price"]),
        "stock": int(product["stock"]),
        "notes": product["notes"]
    })

print(f"Generating embeddings for {len(documents)} products...")
embeddings = model.encode(documents).tolist()

collection.add(
    ids=ids,
    documents=documents,
    embeddings=embeddings,
    metadatas=metadatas
)

print(f"SUCCESS: {collection.count()} products successfully stored in ChromaDB with cosine metric and rich metadata!")
