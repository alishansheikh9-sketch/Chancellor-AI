"""
backend/routes/imei.py
Protected IMEI Management Endpoints (Phase 12):
  POST /imei/register -> register IMEI for a product (ADMIN/MANAGER/STAFF)
  GET  /imei/check    -> lookup by query param ?imei_number=... (ADMIN/MANAGER/STAFF)
  POST /imei/check    -> legacy body lookup (ADMIN/MANAGER/STAFF)
  GET  /imei/history  -> list IMEI registry records (ADMIN/MANAGER; masked for MANAGER)
  GET  /imei/{id}     -> single IMEI record detail (ADMIN/MANAGER/STAFF)
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import IMEIRegistry, Product, User
from backend.schemas import IMEICheckRequest, IMEICheckResponse, IMEIRegisterRequest
from backend.security import mask_imei, require_roles, validate_imei_format, write_audit_log

router = APIRouter(prefix="/imei", tags=["IMEI (Protected)"])


def _format_imei_response(rec: IMEIRegistry, user: User, db: Session) -> IMEICheckResponse:
    product = db.query(Product).filter(Product.id == rec.product_id).first()
    label = f"{product.brand} {product.model}" if product else None
    display_imei = rec.imei_number if user.role == "ADMIN" else mask_imei(rec.imei_number)
    return IMEICheckResponse(
        id=rec.id,
        imei_number=display_imei,
        status=rec.status,
        product_id=rec.product_id,
        product=label,
        sale_id=rec.sale_id,
    )


@router.post("/register", response_model=IMEICheckResponse, status_code=201, summary="Register device IMEI")
def register_imei(
    request: IMEIRegisterRequest,
    user: User = Depends(require_roles("ADMIN", "MANAGER", "STAFF")),
    db: Session = Depends(get_db),
):
    cleaned = validate_imei_format(request.imei_number)
    product = db.query(Product).filter(Product.id == request.product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail=f"Product {request.product_id} not found.")

    if db.query(IMEIRegistry).filter(IMEIRegistry.imei_number == cleaned).first():
        raise HTTPException(status_code=409, detail="IMEI number is already registered.")

    rec = IMEIRegistry(product_id=product.id, imei_number=cleaned, status=request.status)
    db.add(rec)
    db.flush()
    write_audit_log(db, user, "IMEI_REGISTERED", "imei", str(rec.id), f"product={product.id}, imei={mask_imei(cleaned)}")
    db.commit()
    db.refresh(rec)
    return _format_imei_response(rec, user, db)


@router.get("/history", summary="List IMEI history (ADMIN/MANAGER)")
def imei_history(
    status: str | None = Query(None),
    user: User = Depends(require_roles("ADMIN", "MANAGER")),
    db: Session = Depends(get_db),
):
    q = db.query(IMEIRegistry)
    if status:
        q = q.filter(IMEIRegistry.status == status)
    recs = q.order_by(IMEIRegistry.id.desc()).all()
    return {
        "total": len(recs),
        "records": [
            {
                "id": r.id,
                "product_id": r.product_id,
                "imei_number": r.imei_number if user.role == "ADMIN" else mask_imei(r.imei_number),
                "status": r.status,
                "sale_id": r.sale_id,
                "registered_at": r.registered_at,
            }
            for r in recs
        ],
    }


@router.get("/check", response_model=IMEICheckResponse, summary="Check IMEI status via query parameter")
def check_imei_get(
    imei_number: str = Query(..., min_length=15, max_length=20),
    user: User = Depends(require_roles("ADMIN", "MANAGER", "STAFF")),
    db: Session = Depends(get_db),
):
    cleaned = validate_imei_format(imei_number)
    rec = db.query(IMEIRegistry).filter(IMEIRegistry.imei_number == cleaned).first()
    if not rec:
        return IMEICheckResponse(imei_number=mask_imei(cleaned), status="not_found")
    return _format_imei_response(rec, user, db)


@router.post("/check", response_model=IMEICheckResponse, summary="Check IMEI status via POST body")
def check_imei_post(
    request: IMEICheckRequest,
    user: User = Depends(require_roles("ADMIN", "MANAGER", "STAFF")),
    db: Session = Depends(get_db),
):
    cleaned = validate_imei_format(request.imei_number)
    rec = db.query(IMEIRegistry).filter(IMEIRegistry.imei_number == cleaned).first()
    if not rec:
        return IMEICheckResponse(imei_number=mask_imei(cleaned), status="not_found")
    return _format_imei_response(rec, user, db)


@router.get("/{imei_id}", response_model=IMEICheckResponse, summary="Get single IMEI record by ID")
def get_imei_by_id(
    imei_id: int,
    user: User = Depends(require_roles("ADMIN", "MANAGER", "STAFF")),
    db: Session = Depends(get_db),
):
    rec = db.query(IMEIRegistry).filter(IMEIRegistry.id == imei_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail=f"IMEI record {imei_id} not found.")
    return _format_imei_response(rec, user, db)
