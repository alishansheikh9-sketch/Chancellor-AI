"""
backend/routes/sales.py
Sales History & Device Exchange / Trade-In Endpoints (Phase 12):
  GET  /sales          -> list sales (ADMIN/MANAGER/STAFF)
  GET  /sales/history  -> detailed sales history summary (ADMIN/MANAGER)
  GET  /sales/{id}     -> single sale detail (ADMIN/MANAGER/STAFF)
  POST /exchanges      -> atomic old-device return + new-device sale (ADMIN/MANAGER/STAFF)
  GET  /exchanges      -> list exchange records (ADMIN/MANAGER/STAFF)
"""

import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import Exchange, IMEIRegistry, Product, Sale, StockLog, User
from backend.schemas import ExchangeRequest, ExchangeResponse
from backend.security import mask_imei, require_roles, validate_imei_format, write_audit_log

router = APIRouter(tags=["Sales & Exchanges"])


def _serialize_sale(s: Sale, p: Product | None) -> dict:
    return {
        "sale_id": s.id,
        "product_id": s.product_id,
        "product": f"{p.brand} {p.model}" if p else None,
        "quantity": s.quantity,
        "unit_price": s.unit_price if s.unit_price is not None else s.sale_price,
        "sale_price": s.sale_price,
        "total_amount": s.total_amount if s.total_amount is not None else (s.sale_price * s.quantity),
        "payment_method": s.payment_method,
        "payment_status": s.payment_status,
        "imei_masked": mask_imei(s.imei_number),
        "customer_name": s.customer_name,
        "sold_at": s.sold_at,
    }


@router.get("/sales", summary="List sales records")
def list_sales(
    _user: User = Depends(require_roles("ADMIN", "MANAGER", "STAFF")),
    db: Session = Depends(get_db),
):
    rows = db.query(Sale).order_by(Sale.id.desc()).all()
    products = {p.id: p for p in db.query(Product).all()}
    return {"total": len(rows), "sales": [_serialize_sale(s, products.get(s.product_id)) for s in rows]}


@router.get("/sales/history", summary="Sales history with revenue summary (ADMIN/MANAGER)")
def sales_history(
    _user: User = Depends(require_roles("ADMIN", "MANAGER")),
    db: Session = Depends(get_db),
):
    rows = db.query(Sale).order_by(Sale.id.desc()).all()
    products = {p.id: p for p in db.query(Product).all()}
    items = [_serialize_sale(s, products.get(s.product_id)) for s in rows]
    total_revenue = round(sum(i["total_amount"] for i in items), 2)
    return {"total_sales": len(items), "total_revenue_pkr": total_revenue, "sales": items}


@router.get("/sales/{sale_id}", summary="Get single sale by ID")
def get_sale(
    sale_id: int,
    _user: User = Depends(require_roles("ADMIN", "MANAGER", "STAFF")),
    db: Session = Depends(get_db),
):
    s = db.query(Sale).filter(Sale.id == sale_id).first()
    if not s:
        raise HTTPException(status_code=404, detail=f"Sale {sale_id} not found.")
    p = db.query(Product).filter(Product.id == s.product_id).first()
    return _serialize_sale(s, p)


@router.post("/exchanges", response_model=ExchangeResponse, status_code=201, summary="Record atomic device exchange/return")
def create_exchange(
    request: ExchangeRequest,
    user: User = Depends(require_roles("ADMIN", "MANAGER", "STAFF")),
    db: Session = Depends(get_db),
):
    old_p = db.query(Product).filter(Product.id == request.old_product_id).first()
    new_p = db.query(Product).filter(Product.id == request.new_product_id).first()
    if not old_p:
        raise HTTPException(status_code=404, detail=f"Old product {request.old_product_id} not found.")
    if not new_p:
        raise HTTPException(status_code=404, detail=f"New product {request.new_product_id} not found.")
    if new_p.stock < 1:
        raise HTTPException(status_code=400, detail="New product is out of stock.")

    old_imei_clean = validate_imei_format(request.old_imei) if request.old_imei else None
    new_imei_clean = validate_imei_format(request.new_imei) if request.new_imei else None

    new_imei_rec = None
    if new_imei_clean:
        new_imei_rec = db.query(IMEIRegistry).filter(IMEIRegistry.imei_number == new_imei_clean).first()
        if not new_imei_rec:
            raise HTTPException(status_code=404, detail="New device IMEI is not registered.")
        if new_imei_rec.product_id != new_p.id:
            raise HTTPException(status_code=400, detail="New IMEI does not match the selected new product.")
        if new_imei_rec.status == "sold":
            raise HTTPException(status_code=409, detail="New device IMEI is already sold.")

    difference = round(float(request.new_sale_price) - float(request.old_trade_value), 2)
    direction = "customer_pays" if difference > 0 else ("shop_refunds" if difference < 0 else "even")
    ref_code = f"EXC-{uuid.uuid4().hex[:8].upper()}"

    try:
        # 1. Return old device into stock
        old_prev = old_p.stock
        old_p.stock = old_prev + 1
        db.add(StockLog(
            product_id=old_p.id,
            previous_stock=old_prev,
            new_stock=old_p.stock,
            change=1,
            reason=f"Exchange return {ref_code}",
            staff_user_id=user.id,
        ))

        if old_imei_clean:
            old_rec = db.query(IMEIRegistry).filter(IMEIRegistry.imei_number == old_imei_clean).first()
            if old_rec:
                old_rec.status = "returned"
            else:
                db.add(IMEIRegistry(product_id=old_p.id, imei_number=old_imei_clean, status="returned"))

        # 2. Deduct new device from stock
        new_prev = new_p.stock
        new_p.stock = new_prev - 1
        db.add(StockLog(
            product_id=new_p.id,
            previous_stock=new_prev,
            new_stock=new_p.stock,
            change=-1,
            reason=f"Exchange sale {ref_code}",
            staff_user_id=user.id,
        ))

        if new_imei_rec is not None:
            new_imei_rec.status = "sold"

        # 3. Record separate Exchange row
        exc = Exchange(
            reference_code=ref_code,
            old_product_id=old_p.id,
            old_imei=old_imei_clean,
            old_trade_value=float(request.old_trade_value),
            new_product_id=new_p.id,
            new_imei=new_imei_clean,
            new_sale_price=float(request.new_sale_price),
            difference_amount=difference,
            payment_method=request.payment_method,
            payment_status="settled",
            customer_name=request.customer_name,
            staff_user_id=user.id,
            notes=request.notes,
        )
        db.add(exc)
        db.flush()
        write_audit_log(
            db, user, "EXCHANGE_RECORDED", "exchange", ref_code,
            f"old={old_p.id}, new={new_p.id}, diff={difference}",
        )
        db.commit()
        db.refresh(exc)
    except Exception:
        db.rollback()
        raise HTTPException(status_code=500, detail="Exchange failed; transaction rolled back.")

    return ExchangeResponse(
        exchange_id=exc.id,
        reference_code=exc.reference_code,
        old_product_id=exc.old_product_id,
        old_trade_value=exc.old_trade_value,
        new_product_id=exc.new_product_id,
        new_sale_price=exc.new_sale_price,
        difference_amount=exc.difference_amount,
        payment_direction=direction,
        old_imei_masked=mask_imei(exc.old_imei),
        new_imei_masked=mask_imei(exc.new_imei),
        created_at=exc.created_at,
    )


@router.get("/exchanges", summary="List exchange records")
def list_exchanges(
    _user: User = Depends(require_roles("ADMIN", "MANAGER", "STAFF")),
    db: Session = Depends(get_db),
):
    rows = db.query(Exchange).order_by(Exchange.id.desc()).all()
    return {
        "total": len(rows),
        "exchanges": [
            {
                "exchange_id": r.id,
                "reference_code": r.reference_code,
                "old_product_id": r.old_product_id,
                "old_imei_masked": mask_imei(r.old_imei),
                "old_trade_value": r.old_trade_value,
                "new_product_id": r.new_product_id,
                "new_imei_masked": mask_imei(r.new_imei),
                "new_sale_price": r.new_sale_price,
                "difference_amount": r.difference_amount,
                "created_at": r.created_at,
            }
            for r in rows
        ],
    }
