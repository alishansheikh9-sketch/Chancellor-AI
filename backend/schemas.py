"""
backend/schemas.py
Pydantic request / response schemas for FastAPI endpoints.
"""

from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


# ── Product ───────────────────────────────────────────────────────────────────

class ProductBase(BaseModel):
    category:        str
    brand:           str
    model:           str
    variant:         Optional[str] = None
    color:           Optional[str] = None
    condition:       Optional[str] = None
    battery_health:  Optional[str] = None
    pta_status:      Optional[str] = None
    warranty:        Optional[str] = None
    box_accessories: Optional[str] = None
    price:           float
    stock:           int = 0
    notes:           Optional[str] = None


class ProductOut(ProductBase):
    id:         int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ProductListOut(BaseModel):
    total:    int
    products: List[ProductOut]


# ── Chat ──────────────────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=500,
                          example="iPhone 15 Pro Max ka price kya hai?")


class ChatResponse(BaseModel):
    question: str
    answer:   str
    source:   str = "Chancellor AI (RAG + Qwen3-4B)"


# ── Stock ─────────────────────────────────────────────────────────────────────

class StockUpdateRequest(BaseModel):
    product_id: int
    change:     int = Field(..., description="+N to add stock, -N to remove")
    reason:     Optional[str] = "Manual update"


class StockUpdateResponse(BaseModel):
    product_id:  int
    new_stock:   int
    change:      int
    reason:      str


# ── Sale ──────────────────────────────────────────────────────────────────────

class SaleRequest(BaseModel):
    product_id:    int
    quantity:      int = 1
    sale_price:    float
    customer_name: Optional[str] = None


class SaleResponse(BaseModel):
    sale_id:      int
    product_id:   int
    quantity:     int
    sale_price:   float
    remaining_stock: int
    sold_at:      datetime

    class Config:
        from_attributes = True


# ── IMEI ──────────────────────────────────────────────────────────────────────

class IMEICheckRequest(BaseModel):
    imei_number: str = Field(..., min_length=15, max_length=17,
                             example="352099001761481")


class IMEICheckResponse(BaseModel):
    imei_number: str
    status:      str           # available | sold | reserved | not_found
    product:     Optional[str] = None   # brand + model if found


# ── Health ────────────────────────────────────────────────────────────────────

class HealthResponse(BaseModel):
    status:   str = "ok"
    version:  str = "1.0.0"
    database: str
    products: int
