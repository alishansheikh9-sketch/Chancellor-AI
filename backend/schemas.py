"""
backend/schemas.py
Pydantic request / response schemas for Chancellor AI API (Phase 12).
"""

from datetime import datetime
from typing import List, Literal, Optional
from pydantic import BaseModel, Field

RoleType = Literal["ADMIN", "MANAGER", "STAFF", "VIEWER"]
PaymentMethodType = Literal["cash", "bank_transfer", "card", "easypaisa", "jazzcash"]
IMEIStatusType = Literal["available", "reserved", "sold", "returned"]


# ── Auth & Users ──────────────────────────────────────────────────────────────

class LoginRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=60)
    password: str = Field(..., min_length=4, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    username: str
    full_name: str


class UserOut(BaseModel):
    id: int
    username: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


class UserCreateRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=60)
    full_name: str = Field(..., min_length=2, max_length=120)
    password: str = Field(..., min_length=8, max_length=128)
    role: RoleType = "STAFF"


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=4, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)


# ── Product ───────────────────────────────────────────────────────────────────

class ProductBase(BaseModel):
    category:        str = Field(..., min_length=1, max_length=50)
    brand:           str = Field(..., min_length=1, max_length=50)
    model:           str = Field(..., min_length=1, max_length=100)
    variant:         Optional[str] = Field(None, max_length=50)
    color:           Optional[str] = Field(None, max_length=50)
    condition:       Optional[str] = Field(None, max_length=50)
    battery_health:  Optional[str] = Field("N/A", max_length=10)
    pta_status:      Optional[str] = Field("N/A", max_length=30)
    warranty:        Optional[str] = Field(None, max_length=60)
    box_accessories: Optional[str] = Field(None, max_length=80)
    price:           float = Field(..., ge=0)
    stock:           int = Field(0, ge=0)
    notes:           Optional[str] = None


class ProductCreateRequest(ProductBase):
    pass


class ProductUpdateRequest(BaseModel):
    category:        Optional[str] = Field(None, min_length=1, max_length=50)
    brand:           Optional[str] = Field(None, min_length=1, max_length=50)
    model:           Optional[str] = Field(None, min_length=1, max_length=100)
    variant:         Optional[str] = Field(None, max_length=50)
    color:           Optional[str] = Field(None, max_length=50)
    condition:       Optional[str] = Field(None, max_length=50)
    battery_health:  Optional[str] = Field(None, max_length=10)
    pta_status:      Optional[str] = Field(None, max_length=30)
    warranty:        Optional[str] = Field(None, max_length=60)
    box_accessories: Optional[str] = Field(None, max_length=80)
    price:           Optional[float] = Field(None, ge=0)
    stock:           Optional[int] = Field(None, ge=0)
    notes:           Optional[str] = None


class ProductOut(ProductBase):
    id:          int
    is_archived: bool = False
    created_at:  datetime
    updated_at:  datetime

    class Config:
        from_attributes = True


class ProductListOut(BaseModel):
    total:    int
    products: List[ProductOut]


# ── Chat ──────────────────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=500)


class ChatResponse(BaseModel):
    question: str
    answer:   str
    source:   str = "Chancellor AI (Fine-Tuned Qwen3-4B LoRA + Live SQLite RAG)"


# ── Stock ─────────────────────────────────────────────────────────────────────

class StockUpdateRequest(BaseModel):
    product_id: int = Field(..., ge=1)
    change:     int = Field(..., description="+N to add stock, -N to remove")
    reason:     Optional[str] = Field("Manual update", max_length=150)


class StockUpdateResponse(BaseModel):
    product_id:     int
    previous_stock: int
    new_stock:      int
    change:         int
    reason:         str
    recorded_by:    Optional[str] = None


# ── Sale ──────────────────────────────────────────────────────────────────────

class SaleRequest(BaseModel):
    product_id:      int = Field(..., ge=1)
    quantity:        int = Field(1, ge=1, le=500)
    sale_price:      float = Field(..., ge=0)
    payment_method:  PaymentMethodType = "cash"
    payment_status:  Literal["paid", "partial", "pending"] = "paid"
    imei_number:     Optional[str] = Field(None, max_length=20)
    customer_name:   Optional[str] = Field(None, max_length=100)
    idempotency_key: Optional[str] = Field(None, max_length=100)


class SaleResponse(BaseModel):
    sale_id:         int
    product_id:      int
    quantity:        int
    unit_price:      float
    sale_price:      float
    total_amount:    float
    payment_method:  str
    payment_status:  str
    imei_masked:     Optional[str] = None
    remaining_stock: int
    customer_name:   Optional[str] = None
    sold_at:         datetime


# ── Exchange & Return ─────────────────────────────────────────────────────────

class ExchangeRequest(BaseModel):
    old_product_id:  int = Field(..., ge=1)
    old_imei:        Optional[str] = Field(None, max_length=20)
    old_trade_value: float = Field(..., ge=0)
    new_product_id:  int = Field(..., ge=1)
    new_imei:        Optional[str] = Field(None, max_length=20)
    new_sale_price:  float = Field(..., ge=0)
    payment_method:  PaymentMethodType = "cash"
    customer_name:   Optional[str] = Field(None, max_length=100)
    notes:           Optional[str] = None


class ExchangeResponse(BaseModel):
    exchange_id:       int
    reference_code:    str
    old_product_id:    int
    old_trade_value:   float
    new_product_id:    int
    new_sale_price:    float
    difference_amount: float
    payment_direction: str  # "customer_pays" | "shop_refunds" | "even"
    old_imei_masked:   Optional[str] = None
    new_imei_masked:   Optional[str] = None
    created_at:        datetime


# ── IMEI ──────────────────────────────────────────────────────────────────────

class IMEIRegisterRequest(BaseModel):
    product_id:  int = Field(..., ge=1)
    imei_number: str = Field(..., min_length=15, max_length=20)
    status:      IMEIStatusType = "available"


class IMEICheckRequest(BaseModel):
    imei_number: str = Field(..., min_length=15, max_length=20)


class IMEICheckResponse(BaseModel):
    id:          Optional[int] = None
    imei_number: str
    status:      str
    product_id:  Optional[int] = None
    product:     Optional[str] = None
    sale_id:     Optional[int] = None


# ── Health ────────────────────────────────────────────────────────────────────

class HealthResponse(BaseModel):
    status:   str = "ok"
    version:  str = "1.2.0"
    database: str
    products: int
