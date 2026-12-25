"""
agents/tools.py
LangGraph tool definitions for Chancellor AI Agent.

Tools the agent can call:
  1. search_inventory   — query SQLite DB by brand / category / price / stock
  2. get_product        — single product full detail by ID
  3. check_stock        — real-time stock count for a product
  4. rag_search         — semantic ChromaDB search (natural language)
  5. list_out_of_stock  — all products currently out of stock
  6. get_all_brands     — list of brands we carry
"""

import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

from langchain_core.tools import tool
from typing import Optional
from backend.database import SessionLocal
from backend.models import Product


# ── 1. Search Inventory ───────────────────────────────────────────────────────
@tool
def search_inventory(
    brand: Optional[str] = None,
    category: Optional[str] = None,
    max_price: Optional[float] = None,
    min_price: Optional[float] = None,
    in_stock_only: bool = True,
) -> str:
    """
    Search the Chancellor Electronics product database.
    Use this for price queries, availability checks, and product discovery.
    Args:
        brand: Filter by brand name (Apple, Samsung, Google, Xiaomi, Redmi, Anker)
        category: Filter by category (Mobile, Earbuds, Smartwatch, Charger, Power Bank)
        max_price: Maximum price in PKR
        min_price: Minimum price in PKR
        in_stock_only: If True (default), only return available items
    """
    db = SessionLocal()
    try:
        q = db.query(Product)
        if brand:
            q = q.filter(Product.brand.ilike(f"%{brand}%"))
        if category:
            q = q.filter(Product.category.ilike(f"%{category}%"))
        if max_price is not None:
            q = q.filter(Product.price <= max_price)
        if min_price is not None:
            q = q.filter(Product.price >= min_price)
        if in_stock_only:
            q = q.filter(Product.stock > 0)

        products = q.order_by(Product.price).all()

        if not products:
            return "No products found matching those criteria."

        lines = [f"Found {len(products)} product(s):"]
        for p in products:
            battery = f"Battery Health: {p.battery_health}" if p.battery_health and p.battery_health != "N/A" else "Battery Health: N/A"
            lines.append(
                f"  [ID:{p.id}] {p.brand} {p.model} ({p.variant}) | "
                f"Price: Rs. {p.price:,.0f} PKR | PTA: {p.pta_status} | "
                f"Condition: {p.condition} | {battery} | "
                f"Stock: {p.stock} units | Warranty: {p.warranty}"
            )
        return "\n".join(lines)
    finally:
        db.close()


# ── 2. Get Single Product ─────────────────────────────────────────────────────
@tool
def get_product(product_id: int) -> str:
    """
    Get complete details for a specific product by its ID.
    Use when you already know the product ID and need full specifications.
    """
    db = SessionLocal()
    try:
        p = db.query(Product).filter(Product.id == product_id).first()
        if not p:
            return f"No product found with ID {product_id}."
        return (
            f"Product ID: {p.id}\n"
            f"Brand/Model: {p.brand} {p.model}\n"
            f"Variant: {p.variant}\n"
            f"Color: {p.color}\n"
            f"Condition: {p.condition}\n"
            f"Battery Health: {p.battery_health}\n"
            f"PTA Status: {p.pta_status}\n"
            f"Warranty: {p.warranty}\n"
            f"Box/Accessories: {p.box_accessories}\n"
            f"Price: Rs. {p.price:,.0f} PKR\n"
            f"Stock: {p.stock} unit(s)\n"
            f"Notes: {p.notes}"
        )
    finally:
        db.close()


# ── 3. Check Stock ────────────────────────────────────────────────────────────
@tool
def check_stock(product_id: int) -> str:
    """
    Check the real-time stock count for a specific product by ID.
    Returns how many units are currently available.
    """
    db = SessionLocal()
    try:
        p = db.query(Product).filter(Product.id == product_id).first()
        if not p:
            return f"Product ID {product_id} not found."
        if p.stock == 0:
            return f"{p.brand} {p.model} is currently OUT OF STOCK."
        return f"{p.brand} {p.model}: {p.stock} unit(s) available."
    finally:
        db.close()


# ── 4. RAG Search ─────────────────────────────────────────────────────────────
@tool
def rag_search(query: str) -> str:
    """
    Semantic vector search across the product catalogue using ChromaDB.
    Use for natural language queries where you need to find the most relevant products.
    Args:
        query: Natural language product query (e.g. 'budget Samsung phone under 50000')
    """
    from chat_rag import search_relevant_products
    results = search_relevant_products(query, n_results=4)
    if not results:
        return "No relevant products found in the RAG database for that query."
    lines = [f"RAG search returned {len(results)} result(s):"]
    for i, r in enumerate(results, 1):
        m = r["metadata"]
        lines.append(
            f"  [{i}] {m.get('brand','')} {m.get('model','')} "
            f"| Rs. {float(m.get('price',0)):,.0f} | Stock: {m.get('stock',0)} "
            f"| Dist: {r['distance']}"
        )
    return "\n".join(lines)


# ── 5. List Out-of-Stock ──────────────────────────────────────────────────────
@tool
def list_out_of_stock() -> str:
    """
    List all products that are currently out of stock.
    Use when a customer asks what items are unavailable or for restocking info.
    """
    db = SessionLocal()
    try:
        products = db.query(Product).filter(Product.stock == 0).all()
        if not products:
            return "All products are currently in stock."
        lines = ["Out-of-stock products:"]
        for p in products:
            lines.append(f"  [ID:{p.id}] {p.brand} {p.model} ({p.variant}) | Rs. {p.price:,.0f}")
        return "\n".join(lines)
    finally:
        db.close()


# ── 6. Get All Brands ─────────────────────────────────────────────────────────
@tool
def get_all_brands() -> str:
    """
    List all brands available at Chancellor Electronics.
    Use when a customer asks 'what brands do you carry?'
    """
    db = SessionLocal()
    try:
        from sqlalchemy import select
        rows = db.execute(select(Product.brand).distinct().order_by(Product.brand)).fetchall()
        brand_list = [r[0] for r in rows]
        return f"Brands available at Chancellor Electronics: {', '.join(brand_list)}"
    finally:
        db.close()


# ── Tool registry ─────────────────────────────────────────────────────────────
ALL_TOOLS = [
    search_inventory,
    get_product,
    check_stock,
    rag_search,
    list_out_of_stock,
    get_all_brands,
]
