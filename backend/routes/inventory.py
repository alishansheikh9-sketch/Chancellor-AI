"""
backend/routes/inventory.py
GET  /inventory          — list all products (with optional filters)
GET  /inventory/{id}     — single product detail
PUT  /inventory/stock    — update stock count (staff use)
POST /inventory/sale     — record a sale transaction
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Optional

from backend.database import get_db
from backend.models import Product, StockLog, Sale
from backend.schemas import (
    ProductOut, ProductListOut,
    StockUpdateRequest, StockUpdateResponse,
    SaleRequest, SaleResponse,
)

router = APIRouter(prefix="/inventory", tags=["Inventory"])


@router.get("", response_model=ProductListOut, summary="List all products")
def list_products(
    brand:    Optional[str] = Query(None, description="Filter by brand (e.g. Apple, Samsung)"),
    category: Optional[str] = Query(None, description="Filter by category (Mobile, Earbuds, ...)"),
    in_stock: Optional[bool] = Query(None, description="If true, only return products with stock > 0"),
    db: Session = Depends(get_db),
):
    query = db.query(Product)
    if brand:
        query = query.filter(Product.brand.ilike(f"%{brand}%"))
    if category:
        query = query.filter(Product.category.ilike(f"%{category}%"))
    if in_stock is True:
        query = query.filter(Product.stock > 0)
    elif in_stock is False:
        query = query.filter(Product.stock == 0)

    products = query.order_by(Product.id).all()
    return ProductListOut(total=len(products), products=products)


@router.get("/{product_id}", response_model=ProductOut, summary="Get single product by ID")
def get_product(product_id: int, db: Session = Depends(get_db)):
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail=f"Product {product_id} not found.")
    return product


@router.put("/stock", response_model=StockUpdateResponse, summary="Update product stock")
def update_stock(request: StockUpdateRequest, db: Session = Depends(get_db)):
    product = db.query(Product).filter(Product.id == request.product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail=f"Product {request.product_id} not found.")

    new_stock = product.stock + request.change
    if new_stock < 0:
        raise HTTPException(status_code=400, detail="Stock cannot go below 0.")

    product.stock = new_stock

    log = StockLog(
        product_id=product.id,
        change=request.change,
        reason=request.reason or "Manual update",
    )
    db.add(log)
    db.commit()

    return StockUpdateResponse(
        product_id=product.id,
        new_stock=new_stock,
        change=request.change,
        reason=log.reason,
    )


@router.post("/sale", response_model=SaleResponse, summary="Record a product sale")
def record_sale(request: SaleRequest, db: Session = Depends(get_db)):
    product = db.query(Product).filter(Product.id == request.product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail=f"Product {request.product_id} not found.")
    if product.stock < request.quantity:
        raise HTTPException(
            status_code=400,
            detail=f"Insufficient stock. Available: {product.stock}, requested: {request.quantity}."
        )

    # Deduct stock
    product.stock -= request.quantity

    # Record sale
    sale = Sale(
        product_id=product.id,
        quantity=request.quantity,
        sale_price=request.sale_price,
        customer_name=request.customer_name,
    )
    db.add(sale)

    # Stock audit log
    log = StockLog(
        product_id=product.id,
        change=-request.quantity,
        reason=f"Sale to {request.customer_name or 'customer'}",
    )
    db.add(log)
    db.commit()
    db.refresh(sale)

    return SaleResponse(
        sale_id=sale.id,
        product_id=sale.product_id,
        quantity=sale.quantity,
        sale_price=sale.sale_price,
        remaining_stock=product.stock,
        sold_at=sale.sold_at,
    )
