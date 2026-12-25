"""
backend/routes/inventory.py
Product CRUD, Stock Management & Atomic Sale Processing (Phase 12).
  GET    /inventory         -> public catalogue listing (excludes archived by default)
  GET    /inventory/{id}    -> public single product detail
  POST   /inventory         -> create product (ADMIN/MANAGER) + RAG sync
  PUT    /inventory/{id}    -> update product (ADMIN/MANAGER) + RAG sync
  DELETE /inventory/{id}    -> archive if history exists, else delete (ADMIN/MANAGER) + RAG sync
  PUT    /inventory/stock   -> atomic stock adjustment + full StockLog (ADMIN/MANAGER/STAFF)
  POST   /inventory/sale    -> atomic sale + stock deduct + IMEI sold + idempotency (ADMIN/MANAGER/STAFF)
"""

import logging
import os
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import IMEIRegistry, Product, Sale, StockLog, User
from backend.schemas import (
    ProductCreateRequest,
    ProductListOut,
    ProductOut,
    ProductUpdateRequest,
    SaleRequest,
    SaleResponse,
    StockUpdateRequest,
    StockUpdateResponse,
)
from backend.security import mask_imei, require_roles, validate_imei_format, write_audit_log

logger = logging.getLogger("chancellor.inventory")
router = APIRouter(prefix="/inventory", tags=["Inventory"])


def _safe_sync_rag(product_id: int, delete: bool = False):
    """Best-effort ChromaDB sync (skipped during isolated unit tests via SKIP_RAG_SYNC=1)."""
    if os.getenv("SKIP_RAG_SYNC", "0") == "1":
        return
    try:
        from rag.sync_rag import delete_product_from_rag, sync_product
        if delete:
            delete_product_from_rag(product_id)
        else:
            sync_product(product_id)
    except Exception as e:
        logger.warning(f"RAG sync warning for product {product_id}: {e}")


@router.get("", response_model=ProductListOut, summary="List all products")
def list_products(
    brand: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    in_stock: Optional[bool] = Query(None),
    include_archived: bool = Query(False),
    db: Session = Depends(get_db),
):
    query = db.query(Product)
    if not include_archived:
        query = query.filter(Product.is_archived == False)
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


@router.put("/stock", response_model=StockUpdateResponse, summary="Update product stock (ADMIN/MANAGER/STAFF)")
def update_stock(
    request: StockUpdateRequest,
    user: User = Depends(require_roles("ADMIN", "MANAGER", "STAFF")),
    db: Session = Depends(get_db),
):
    product = db.query(Product).filter(Product.id == request.product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail=f"Product {request.product_id} not found.")
    if product.is_archived:
        raise HTTPException(status_code=400, detail="Cannot update stock of an archived product.")

    previous_stock = product.stock
    new_stock = previous_stock + request.change
    if new_stock < 0:
        raise HTTPException(status_code=400, detail=f"Stock cannot go below 0 (current: {previous_stock}).")

    try:
        product.stock = new_stock
        log = StockLog(
            product_id=product.id,
            previous_stock=previous_stock,
            new_stock=new_stock,
            change=request.change,
            reason=request.reason or "Manual update",
            staff_user_id=user.id,
        )
        db.add(log)
        write_audit_log(
            db, user, "STOCK_UPDATED", "product", str(product.id),
            f"{previous_stock}->{new_stock} ({request.change:+d}) reason={log.reason}",
        )
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(status_code=500, detail="Stock update failed; transaction rolled back.")

    return StockUpdateResponse(
        product_id=product.id,
        previous_stock=previous_stock,
        new_stock=new_stock,
        change=request.change,
        reason=log.reason,
        recorded_by=user.username,
    )


@router.get("/{product_id}", response_model=ProductOut, summary="Get single product by ID")
def get_product(product_id: int, db: Session = Depends(get_db)):
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail=f"Product {product_id} not found.")
    return product


@router.post("", response_model=ProductOut, status_code=201, summary="Create product (ADMIN/MANAGER)")
def create_product(
    request: ProductCreateRequest,
    user: User = Depends(require_roles("ADMIN", "MANAGER")),
    db: Session = Depends(get_db),
):
    # Prevent accidental duplicate active product with same brand+model+variant+condition+pta_status
    dup = (
        db.query(Product)
        .filter(
            Product.is_archived == False,
            Product.brand.ilike(request.brand.strip()),
            Product.model.ilike(request.model.strip()),
            Product.variant == (request.variant or ""),
            Product.condition == (request.condition or ""),
            Product.pta_status == (request.pta_status or "N/A"),
        )
        .first()
    )
    if dup:
        raise HTTPException(
            status_code=409,
            detail=f"Duplicate product already exists (ID {dup.id}: {dup.brand} {dup.model}).",
        )

    product = Product(
        category=request.category.strip(),
        brand=request.brand.strip(),
        model=request.model.strip(),
        variant=request.variant,
        color=request.color,
        condition=request.condition,
        battery_health=request.battery_health or "N/A",
        pta_status=request.pta_status or "N/A",
        warranty=request.warranty,
        box_accessories=request.box_accessories,
        price=request.price,
        stock=request.stock,
        notes=request.notes,
        is_archived=False,
    )
    db.add(product)
    db.flush()

    if product.stock > 0:
        db.add(StockLog(
            product_id=product.id,
            previous_stock=0,
            new_stock=product.stock,
            change=product.stock,
            reason="Initial stock on product creation",
            staff_user_id=user.id,
        ))
    write_audit_log(db, user, "PRODUCT_CREATED", "product", str(product.id), f"{product.brand} {product.model}")
    db.commit()
    db.refresh(product)

    _safe_sync_rag(product.id, delete=False)
    return product


@router.put("/{product_id}", response_model=ProductOut, summary="Update product (ADMIN/MANAGER)")
def update_product(
    product_id: int,
    request: ProductUpdateRequest,
    user: User = Depends(require_roles("ADMIN", "MANAGER")),
    db: Session = Depends(get_db),
):
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail=f"Product {product_id} not found.")

    updates = request.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(status_code=400, detail="No fields provided for update.")

    prev_stock = product.stock
    for field, value in updates.items():
        setattr(product, field, value)

    if "stock" in updates and updates["stock"] != prev_stock:
        db.add(StockLog(
            product_id=product.id,
            previous_stock=prev_stock,
            new_stock=product.stock,
            change=product.stock - prev_stock,
            reason="Manual stock update via product edit",
            staff_user_id=user.id,
        ))

    write_audit_log(db, user, "PRODUCT_UPDATED", "product", str(product.id), f"fields={list(updates.keys())}")
    db.commit()
    db.refresh(product)

    _safe_sync_rag(product.id, delete=product.is_archived)
    return product


@router.delete("/{product_id}", summary="Archive or delete product (ADMIN/MANAGER)")
def delete_product(
    product_id: int,
    user: User = Depends(require_roles("ADMIN", "MANAGER")),
    db: Session = Depends(get_db),
):
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail=f"Product {product_id} not found.")

    has_history = (
        db.query(Sale).filter(Sale.product_id == product_id).first() is not None
        or db.query(IMEIRegistry).filter(IMEIRegistry.product_id == product_id).first() is not None
        or db.query(StockLog).filter(StockLog.product_id == product_id).first() is not None
    )

    if has_history:
        product.is_archived = True
        product.stock = 0
        write_audit_log(db, user, "PRODUCT_ARCHIVED", "product", str(product.id), "Preserved due to transaction history")
        db.commit()
        _safe_sync_rag(product.id, delete=True)
        return {"status": "archived", "product_id": product_id, "message": "Product archived safely because history exists."}

    write_audit_log(db, user, "PRODUCT_DELETED", "product", str(product.id), f"{product.brand} {product.model}")
    db.delete(product)
    db.commit()
    _safe_sync_rag(product_id, delete=True)
    return {"status": "deleted", "product_id": product_id, "message": "Product deleted."}


@router.post("/sale", response_model=SaleResponse, status_code=201, summary="Record an atomic sale (ADMIN/MANAGER/STAFF)")
def record_sale(
    request: SaleRequest,
    user: User = Depends(require_roles("ADMIN", "MANAGER", "STAFF")),
    db: Session = Depends(get_db),
):
    # Idempotency check (prevents duplicate sales on retried requests)
    if request.idempotency_key:
        existing_sale = db.query(Sale).filter(Sale.idempotency_key == request.idempotency_key.strip()).first()
        if existing_sale:
            raise HTTPException(
                status_code=409,
                detail=f"Duplicate sale rejected (existing sale_id={existing_sale.id}).",
            )

    product = db.query(Product).filter(Product.id == request.product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail=f"Product {request.product_id} not found.")
    if product.is_archived:
        raise HTTPException(status_code=400, detail="Cannot sell an archived product.")
    if product.stock < request.quantity:
        raise HTTPException(
            status_code=400,
            detail=f"Insufficient stock. Available: {product.stock}, requested: {request.quantity}.",
        )

    cleaned_imei = None
    imei_rec = None
    if request.imei_number:
        if request.quantity != 1:
            raise HTTPException(status_code=400, detail="Quantity must be 1 when attaching a single IMEI number.")
        cleaned_imei = validate_imei_format(request.imei_number)
        imei_rec = db.query(IMEIRegistry).filter(IMEIRegistry.imei_number == cleaned_imei).first()
        if not imei_rec:
            raise HTTPException(status_code=404, detail="Provided IMEI is not registered in inventory.")
        if imei_rec.product_id != product.id:
            raise HTTPException(status_code=400, detail="IMEI does not belong to the selected product.")
        if imei_rec.status == "sold":
            raise HTTPException(status_code=409, detail="This IMEI has already been sold and cannot be sold again.")

    total_amount = round(float(request.sale_price) * request.quantity, 2)
    previous_stock = product.stock

    try:
        product.stock = previous_stock - request.quantity

        sale = Sale(
            product_id=product.id,
            quantity=request.quantity,
            unit_price=float(request.sale_price),
            sale_price=float(request.sale_price),
            total_amount=total_amount,
            payment_method=request.payment_method,
            payment_status=request.payment_status,
            imei_number=cleaned_imei,
            customer_name=request.customer_name,
            staff_user_id=user.id,
            idempotency_key=request.idempotency_key.strip() if request.idempotency_key else None,
        )
        db.add(sale)
        db.flush()

        if imei_rec is not None:
            imei_rec.status = "sold"
            imei_rec.sale_id = sale.id

        db.add(StockLog(
            product_id=product.id,
            previous_stock=previous_stock,
            new_stock=product.stock,
            change=-request.quantity,
            reason=f"Sale #{sale.id} ({request.payment_method})",
            staff_user_id=user.id,
        ))
        write_audit_log(
            db, user, "SALE_RECORDED", "sale", str(sale.id),
            f"product={product.id}, qty={request.quantity}, total={total_amount}, imei={mask_imei(cleaned_imei)}",
        )
        db.commit()
        db.refresh(sale)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Duplicate sale or conflicting constraint; rolled back.")
    except Exception:
        db.rollback()
        raise HTTPException(status_code=500, detail="Sale failed; transaction rolled back.")

    return SaleResponse(
        sale_id=sale.id,
        product_id=sale.product_id,
        quantity=sale.quantity,
        unit_price=sale.unit_price,
        sale_price=sale.sale_price,
        total_amount=sale.total_amount,
        payment_method=sale.payment_method,
        payment_status=sale.payment_status,
        imei_masked=mask_imei(sale.imei_number),
        remaining_stock=product.stock,
        customer_name=sale.customer_name,
        sold_at=sale.sold_at,
    )
