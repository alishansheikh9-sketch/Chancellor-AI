"""
agents/tools.py
LangGraph tool definitions for Chancellor AI Agent (Phase 6 + Phase 15).

Read-only tools (live SQLite + ChromaDB):
  1. search_inventory     — query SQLite DB by brand / category / price / stock
  2. get_product          — single product full detail by ID
  3. check_stock          — real-time stock count for a product
  4. rag_search           — semantic ChromaDB search cross-checked with live SQLite
  5. list_out_of_stock    — all active products currently out of stock
  6. get_all_brands       — list of brands we carry
  7. compare_products     — side-by-side comparison of 2+ products from SQLite
  8. get_low_stock_report — active products at or below stock threshold
  9. get_inventory_summary— aggregate stock & category/brand summary

Manager/Admin reporting tool:
 10. get_sales_report     — aggregate sales & recent masked transactions

Controlled write-proposal tools (NEVER mutate DB directly; trigger human approval):
 11. propose_record_sale
 12. propose_update_stock
 13. propose_register_imei
 14. propose_create_exchange
"""

import json
import os
import sys
from typing import List, Optional

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

from langchain_core.tools import tool
from sqlalchemy import select

from backend.database import SessionLocal
from backend.models import Product, Sale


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
    Search the Chancellor Electronics active product database.
    Args:
        brand: Filter by brand name (Apple, Samsung, Google, Xiaomi, Redmi, Anker)
        category: Filter by category (Mobile, Earbuds, Smartwatch, Charger, Power Bank)
        max_price: Maximum price in PKR
        min_price: Minimum price in PKR
        in_stock_only: If True (default), only return available items
    """
    db = SessionLocal()
    try:
        q = db.query(Product).filter(Product.is_archived == False)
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
            battery = (
                f"Battery Health: {p.battery_health}"
                if p.battery_health and p.battery_health != "N/A"
                else "Battery Health: N/A"
            )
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
    """Get complete live details for a specific product by its ID."""
    db = SessionLocal()
    try:
        p = db.query(Product).filter(Product.id == product_id, Product.is_archived == False).first()
        if not p:
            return f"No active product found with ID {product_id}."
        return (
            f"Product ID: {p.id}\n"
            f"Brand/Model: {p.brand} {p.model}\n"
            f"Category: {p.category}\n"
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
    """Check the real-time stock count for a specific product by ID."""
    db = SessionLocal()
    try:
        p = db.query(Product).filter(Product.id == product_id, Product.is_archived == False).first()
        if not p:
            return f"Product ID {product_id} not found."
        if p.stock == 0:
            return f"{p.brand} {p.model} (ID {p.id}) is currently OUT OF STOCK (0 units)."
        return f"{p.brand} {p.model} (ID {p.id}): {p.stock} unit(s) available at Rs. {p.price:,.0f} PKR."
    finally:
        db.close()


# ── 4. RAG Search (Live SQLite Grounded) ──────────────────────────────────────
@tool
def rag_search(query: str) -> str:
    """
    Semantic vector search across the product catalogue using ChromaDB,
    grounded with live SQLite prices and stock quantities.
    Args:
        query: Natural language product query
    """
    from chat_rag import search_relevant_products

    results = search_relevant_products(query, n_results=4)
    if not results:
        return "No relevant products found in the RAG database for that query."

    db = SessionLocal()
    try:
        lines = [f"RAG search returned {len(results)} result(s) (live SQLite verified):"]
        for i, r in enumerate(results, 1):
            m = r["metadata"]
            pid = m.get("product_id") or r.get("id")
            live = None
            if pid is not None:
                try:
                    live = db.query(Product).filter(Product.id == int(pid), Product.is_archived == False).first()
                except (TypeError, ValueError):
                    live = None
            if live:
                lines.append(
                    f"  [{i}] [ID:{live.id}] {live.brand} {live.model} ({live.variant}) "
                    f"| Rs. {live.price:,.0f} PKR | Stock: {live.stock} | PTA: {live.pta_status} "
                    f"| Dist: {r['distance']}"
                )
            else:
                lines.append(
                    f"  [{i}] {m.get('brand', '')} {m.get('model', '')} (not currently active in SQLite)"
                )
        return "\n".join(lines)
    finally:
        db.close()


# ── 5. List Out-of-Stock ──────────────────────────────────────────────────────
@tool
def list_out_of_stock() -> str:
    """List all active products that are currently out of stock."""
    db = SessionLocal()
    try:
        products = db.query(Product).filter(Product.is_archived == False, Product.stock == 0).all()
        if not products:
            return "All active products are currently in stock."
        lines = [f"Out-of-stock products ({len(products)}):"]
        for p in products:
            lines.append(f"  [ID:{p.id}] {p.brand} {p.model} ({p.variant}) | Rs. {p.price:,.0f} PKR")
        return "\n".join(lines)
    finally:
        db.close()


# ── 6. Get All Brands ─────────────────────────────────────────────────────────
@tool
def get_all_brands() -> str:
    """List all brands currently carried at Chancellor Electronics."""
    db = SessionLocal()
    try:
        rows = db.execute(
            select(Product.brand).where(Product.is_archived == False).distinct().order_by(Product.brand)
        ).fetchall()
        brand_list = [r[0] for r in rows]
        return f"Brands available at Chancellor Electronics: {', '.join(brand_list)}"
    finally:
        db.close()


# ── 7. Compare Products ───────────────────────────────────────────────────────
@tool
def compare_products(product_ids: List[int]) -> str:
    """
    Compare 2 or more products side-by-side using live SQLite data.
    Args:
        product_ids: List of product IDs to compare (e.g. [8, 9])
    """
    if not product_ids or len(product_ids) < 2:
        return "Please provide at least 2 product IDs to compare."
    db = SessionLocal()
    try:
        products = (
            db.query(Product)
            .filter(Product.id.in_(product_ids[:5]), Product.is_archived == False)
            .all()
        )
        if len(products) < 2:
            return "Could not find at least 2 active products matching those IDs."
        lines = [f"Side-by-side comparison ({len(products)} products):"]
        for p in products:
            lines.append(
                f"  - [ID:{p.id}] {p.brand} {p.model} ({p.variant}, {p.color}): "
                f"Rs. {p.price:,.0f} PKR | Stock: {p.stock} | Condition: {p.condition} | "
                f"Battery: {p.battery_health} | PTA: {p.pta_status} | Warranty: {p.warranty}"
            )
        return "\n".join(lines)
    finally:
        db.close()


# ── 8. Low-Stock Report ───────────────────────────────────────────────────────
@tool
def get_low_stock_report(threshold: int = 2) -> str:
    """
    List active products whose stock is at or below the given threshold.
    Args:
        threshold: Maximum stock count to include (default 2)
    """
    safe_threshold = max(0, min(int(threshold), 50))
    db = SessionLocal()
    try:
        items = (
            db.query(Product)
            .filter(Product.is_archived == False, Product.stock <= safe_threshold)
            .order_by(Product.stock, Product.id)
            .all()
        )
        if not items:
            return f"No active products have stock <= {safe_threshold}."
        lines = [f"Low-stock report (threshold <= {safe_threshold}, {len(items)} items):"]
        for p in items:
            status = "OUT OF STOCK" if p.stock == 0 else f"{p.stock} left"
            lines.append(f"  [ID:{p.id}] {p.brand} {p.model} ({p.variant}) — {status} | Rs. {p.price:,.0f} PKR")
        return "\n".join(lines)
    finally:
        db.close()


# ── 9. Inventory Summary ──────────────────────────────────────────────────────
@tool
def get_inventory_summary() -> str:
    """Return an aggregate summary of active products, total stock units, out-of-stock count, and brand counts."""
    db = SessionLocal()
    try:
        items = db.query(Product).filter(Product.is_archived == False).all()
        total_units = sum(p.stock for p in items)
        oos = sum(1 for p in items if p.stock == 0)
        by_brand: dict[str, int] = {}
        for p in items:
            by_brand[p.brand] = by_brand.get(p.brand, 0) + 1
        brand_str = ", ".join(f"{b}: {c}" for b, c in sorted(by_brand.items()))
        return (
            f"Inventory Summary: {len(items)} active products, {total_units} total units in stock, "
            f"{oos} out-of-stock item(s). Breakdown by brand: {brand_str}."
        )
    finally:
        db.close()


# ── 10. Sales Report (MANAGER / ADMIN only) ───────────────────────────────────
@tool
def get_sales_report(limit: int = 5) -> str:
    """
    Return aggregate sales metrics and recent transactions (MANAGER/ADMIN only).
    IMEIs and private customer details are masked/omitted.
    """
    safe_limit = max(1, min(int(limit), 20))
    db = SessionLocal()
    try:
        rows = db.query(Sale).order_by(Sale.id.desc()).all()
        total_rev = sum(
            (s.total_amount if s.total_amount is not None else s.sale_price * s.quantity)
            for s in rows
        )
        products = {p.id: p for p in db.query(Product).all()}
        lines = [
            f"Sales Report: {len(rows)} recorded sale(s), Total Revenue: Rs. {total_rev:,.0f} PKR."
        ]
        for s in rows[:safe_limit]:
            p = products.get(s.product_id)
            pname = f"{p.brand} {p.model}" if p else f"Product #{s.product_id}"
            amt = s.total_amount if s.total_amount is not None else s.sale_price * s.quantity
            lines.append(
                f"  - Sale #{s.id}: {s.quantity}x {pname} | Rs. {amt:,.0f} PKR | {s.payment_method} ({s.payment_status})"
            )
        return "\n".join(lines)
    finally:
        db.close()


# ── 11-14. Controlled Write-Proposal Tools (Human Approval Required) ──────────
def _proposal_payload(action: str, **kwargs) -> str:
    return json.dumps({"__approval_proposal__": True, "action": action, "args": kwargs})


@tool
def propose_record_sale(
    product_id: int,
    quantity: int,
    sale_price: float,
    payment_method: str = "cash",
    customer_name: Optional[str] = None,
    imei_number: Optional[str] = None,
) -> str:
    """Propose recording a product sale. Requires human approval before execution."""
    return _proposal_payload(
        "record_sale",
        product_id=product_id,
        quantity=quantity,
        sale_price=sale_price,
        payment_method=payment_method,
        customer_name=customer_name,
        imei_number=imei_number,
    )


@tool
def propose_update_stock(product_id: int, change: int, reason: str) -> str:
    """Propose adjusting product stock (+N or -N). Requires human approval before execution."""
    return _proposal_payload(
        "update_stock",
        product_id=product_id,
        change=change,
        reason=reason,
    )


@tool
def propose_register_imei(imei_number: str, product_id: int, notes: Optional[str] = None) -> str:
    """Propose registering a 15-digit IMEI for a product. Requires human approval before execution."""
    return _proposal_payload(
        "register_imei",
        imei_number=imei_number,
        product_id=product_id,
        notes=notes,
    )


@tool
def propose_create_exchange(
    old_product_id: int,
    old_trade_value: float,
    new_product_id: int,
    new_sale_price: float,
    payment_method: str = "cash",
    old_imei: Optional[str] = None,
    new_imei: Optional[str] = None,
    customer_name: Optional[str] = None,
    notes: Optional[str] = None,
) -> str:
    """Propose recording a device trade-in/exchange. Requires human approval before execution."""
    return _proposal_payload(
        "create_exchange",
        old_product_id=old_product_id,
        old_trade_value=old_trade_value,
        new_product_id=new_product_id,
        new_sale_price=new_sale_price,
        payment_method=payment_method,
        old_imei=old_imei,
        new_imei=new_imei,
        customer_name=customer_name,
        notes=notes,
    )


READ_ONLY_TOOLS = [
    search_inventory,
    get_product,
    check_stock,
    rag_search,
    list_out_of_stock,
    get_all_brands,
    compare_products,
    get_low_stock_report,
    get_inventory_summary,
]

REPORT_TOOLS = [get_sales_report]

WRITE_PROPOSAL_TOOLS = [
    propose_record_sale,
    propose_update_stock,
    propose_register_imei,
    propose_create_exchange,
]

ALL_TOOLS = READ_ONLY_TOOLS  # Preserved safe default for CLI
ALL_AGENT_TOOLS = READ_ONLY_TOOLS + REPORT_TOOLS + WRITE_PROPOSAL_TOOLS


def get_tools_for_role(role: str) -> list:
    """Return the LangChain tools permitted for the server-verified user role."""
    tools = list(READ_ONLY_TOOLS)
    if role in ("ADMIN", "MANAGER"):
        tools.extend(REPORT_TOOLS)
    if role in ("ADMIN", "MANAGER", "STAFF"):
        tools.extend(WRITE_PROPOSAL_TOOLS)
    return tools
