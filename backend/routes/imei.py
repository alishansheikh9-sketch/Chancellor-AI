"""
backend/routes/imei.py
POST /imei/check  — look up an IMEI number (staff only, requires API key).

IMEI data is sensitive. This endpoint requires the X-API-Key header.
Default dev key: "chancellor-staff-key-2026" (set via STAFF_API_KEY env var).
"""

import os
from fastapi import APIRouter, Depends, HTTPException, Header
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import IMEIRegistry, Product
from backend.schemas import IMEICheckRequest, IMEICheckResponse

router = APIRouter(prefix="/imei", tags=["IMEI (Staff Only)"])

STAFF_API_KEY = os.getenv("STAFF_API_KEY", "chancellor-staff-key-2026")


def verify_api_key(x_api_key: str = Header(..., alias="X-API-Key")):
    """Simple API key authentication for staff-only endpoints."""
    if x_api_key != STAFF_API_KEY:
        raise HTTPException(status_code=403, detail="Invalid or missing API key.")
    return x_api_key


@router.post(
    "/check",
    response_model=IMEICheckResponse,
    summary="Check IMEI status (staff only)",
    dependencies=[Depends(verify_api_key)],
)
def check_imei(request: IMEICheckRequest, db: Session = Depends(get_db)):
    """
    Look up an IMEI number in the registry.
    Returns status: available | sold | reserved | not_found.
    Requires X-API-Key header (staff authentication).
    """
    record = (
        db.query(IMEIRegistry)
        .filter(IMEIRegistry.imei_number == request.imei_number)
        .first()
    )

    if not record:
        return IMEICheckResponse(
            imei_number=request.imei_number,
            status="not_found",
            product=None,
        )

    product = db.query(Product).filter(Product.id == record.product_id).first()
    product_label = f"{product.brand} {product.model}" if product else None

    return IMEICheckResponse(
        imei_number=request.imei_number,
        status=record.status,
        product=product_label,
    )
