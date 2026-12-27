"""
backend/models.py
SQLAlchemy ORM models for Chancellor Electronics (Phase 12).

Tables:
  - products        : Product catalogue (is_archived enables safe archival)
  - users           : Staff accounts (bcrypt hashed passwords + RBAC role)
  - stock_log       : Full stock movement audit trail
  - sales           : Atomic sales records with idempotency & IMEI link
  - imei_registry   : Individual device IMEIs (restricted access)
  - exchanges       : Device trade-in / exchange & return records
  - audit_logs      : Security & operational audit trail (no secrets/full IMEIs)
  - dealers         : Dealer / supplier master records (ledger readiness)
  - dealer_purchases: Purchases from dealers (supports 50/50 partner share)
  - dealer_payments : Payments made to dealers
"""

from datetime import datetime
from sqlalchemy import (
    Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text
)
from sqlalchemy.orm import relationship
from backend.database import Base


class User(Base):
    __tablename__ = "users"

    id            = Column(Integer, primary_key=True, index=True)
    username      = Column(String(60), unique=True, nullable=False, index=True)
    full_name     = Column(String(120), nullable=False)
    password_hash = Column(String(255), nullable=False)
    role          = Column(String(20), nullable=False, default="VIEWER")  # ADMIN | MANAGER | STAFF | VIEWER
    is_active     = Column(Boolean, default=True, nullable=False)
    created_at    = Column(DateTime, default=datetime.utcnow)


class Product(Base):
    __tablename__ = "products"

    id              = Column(Integer, primary_key=True, index=True)
    category        = Column(String(50), nullable=False)
    brand           = Column(String(50), nullable=False, index=True)
    model           = Column(String(100), nullable=False, index=True)
    variant         = Column(String(50))
    color           = Column(String(50))
    condition       = Column(String(50))
    battery_health  = Column(String(10))
    pta_status      = Column(String(30))
    warranty        = Column(String(60))
    box_accessories = Column(String(80))
    price           = Column(Float, nullable=False)
    stock           = Column(Integer, default=0, nullable=False)
    notes           = Column(Text)
    is_archived     = Column(Boolean, default=False, nullable=False)
    created_at      = Column(DateTime, default=datetime.utcnow)
    updated_at      = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    stock_logs   = relationship("StockLog",    back_populates="product")
    sales        = relationship("Sale",        back_populates="product")
    imei_records = relationship("IMEIRegistry", back_populates="product")


class StockLog(Base):
    __tablename__ = "stock_log"

    id             = Column(Integer, primary_key=True, index=True)
    product_id     = Column(Integer, ForeignKey("products.id"), nullable=False, index=True)
    previous_stock = Column(Integer, nullable=True)
    new_stock      = Column(Integer, nullable=True)
    change         = Column(Integer, nullable=False)
    reason         = Column(String(150))
    staff_user_id  = Column(Integer, ForeignKey("users.id"), nullable=True)
    recorded_at    = Column(DateTime, default=datetime.utcnow)

    product = relationship("Product", back_populates="stock_logs")


class Sale(Base):
    __tablename__ = "sales"

    id              = Column(Integer, primary_key=True, index=True)
    product_id      = Column(Integer, ForeignKey("products.id"), nullable=False, index=True)
    quantity        = Column(Integer, default=1, nullable=False)
    unit_price      = Column(Float, nullable=True)
    sale_price      = Column(Float, nullable=False)
    total_amount    = Column(Float, nullable=True)
    payment_method  = Column(String(40), default="cash")       # cash | bank_transfer | card | easypaisa | jazzcash
    payment_status  = Column(String(30), default="paid")       # paid | partial | pending
    imei_number     = Column(String(20), nullable=True)
    customer_name   = Column(String(100))
    staff_user_id   = Column(Integer, ForeignKey("users.id"), nullable=True)
    idempotency_key = Column(String(100), unique=True, nullable=True, index=True)
    sold_at         = Column(DateTime, default=datetime.utcnow)

    product = relationship("Product", back_populates="sales")


class IMEIRegistry(Base):
    """
    Restricted device-level IMEI tracking — never indexed into ChromaDB or exposed in public chat.
    """
    __tablename__ = "imei_registry"

    id            = Column(Integer, primary_key=True, index=True)
    product_id    = Column(Integer, ForeignKey("products.id"), nullable=False, index=True)
    imei_number   = Column(String(20), unique=True, nullable=False, index=True)
    status        = Column(String(20), default="available", nullable=False)  # available | reserved | sold | returned
    sale_id       = Column(Integer, ForeignKey("sales.id"), nullable=True)
    registered_at = Column(DateTime, default=datetime.utcnow)
    updated_at    = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    product = relationship("Product", back_populates="imei_records")


class Exchange(Base):
    __tablename__ = "exchanges"

    id                = Column(Integer, primary_key=True, index=True)
    reference_code    = Column(String(60), unique=True, nullable=False, index=True)
    old_product_id    = Column(Integer, ForeignKey("products.id"), nullable=False)
    old_imei          = Column(String(20), nullable=True)
    old_trade_value   = Column(Float, nullable=False)
    new_product_id    = Column(Integer, ForeignKey("products.id"), nullable=False)
    new_imei          = Column(String(20), nullable=True)
    new_sale_price    = Column(Float, nullable=False)
    difference_amount = Column(Float, nullable=False)   # positive = customer pays extra, negative = shop refunds
    payment_method    = Column(String(40), default="cash")
    payment_status    = Column(String(30), default="settled")
    customer_name     = Column(String(100))
    staff_user_id     = Column(Integer, ForeignKey("users.id"), nullable=True)
    notes             = Column(Text)
    created_at        = Column(DateTime, default=datetime.utcnow)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id             = Column(Integer, primary_key=True, index=True)
    actor_user_id  = Column(Integer, ForeignKey("users.id"), nullable=True)
    actor_username = Column(String(60), nullable=True)
    action         = Column(String(60), nullable=False, index=True)
    entity_type    = Column(String(40), nullable=False)
    entity_id      = Column(String(40), nullable=True)
    details        = Column(Text)
    created_at     = Column(DateTime, default=datetime.utcnow)


# ── Dealer Ledger Readiness Models (Part B9) ──────────────────────────────────
class Dealer(Base):
    __tablename__ = "dealers"

    id          = Column(Integer, primary_key=True, index=True)
    name        = Column(String(120), unique=True, nullable=False)
    contact     = Column(String(60))
    market_area = Column(String(100), default="Saddar Mobile Market, Karachi")
    notes       = Column(Text)
    created_at  = Column(DateTime, default=datetime.utcnow)


class DealerPurchase(Base):
    __tablename__ = "dealer_purchases"

    id                  = Column(Integer, primary_key=True, index=True)
    dealer_id           = Column(Integer, ForeignKey("dealers.id"), nullable=False, index=True)
    product_id          = Column(Integer, ForeignKey("products.id"), nullable=True)
    description         = Column(String(200), nullable=False)
    quantity            = Column(Integer, default=1, nullable=False)
    total_cost          = Column(Float, nullable=False)
    is_shared_purchase  = Column(Boolean, default=False, nullable=False)
    partner_share_ratio = Column(Float, default=0.5, nullable=False)  # 0.5 = 50/50 split
    partner_contribution= Column(Float, default=0.0, nullable=False)
    purchased_at        = Column(DateTime, default=datetime.utcnow)


class DealerPayment(Base):
    __tablename__ = "dealer_payments"

    id             = Column(Integer, primary_key=True, index=True)
    dealer_id      = Column(Integer, ForeignKey("dealers.id"), nullable=False, index=True)
    amount         = Column(Float, nullable=False)
    payment_method = Column(String(40), default="cash")
    reference      = Column(String(100))
    paid_at        = Column(DateTime, default=datetime.utcnow)


# ── Phase 15: LangGraph Agent Executions & Human Approvals ────────────────────
class AgentExecution(Base):
    __tablename__ = "agent_executions"

    id               = Column(Integer, primary_key=True, index=True)
    execution_id     = Column(String(64), unique=True, nullable=False, index=True)
    idempotency_key  = Column(String(100), unique=True, nullable=True, index=True)
    user_id          = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    username         = Column(String(60), nullable=False)
    user_role        = Column(String(20), nullable=False)
    instruction      = Column(Text, nullable=False)
    status           = Column(String(30), nullable=False, index=True)  # completed, needs_approval, failed
    message          = Column(Text, nullable=False)
    tool_calls_json  = Column(Text, default="[]", nullable=False)
    result_data_json = Column(Text, default="{}", nullable=False)
    approval_id      = Column(String(64), nullable=True, index=True)
    model_backend    = Column(String(40), nullable=True)
    latency_s        = Column(Float, nullable=True)
    created_at       = Column(DateTime, default=datetime.utcnow)


class AgentApproval(Base):
    __tablename__ = "agent_approvals"

    id                    = Column(Integer, primary_key=True, index=True)
    approval_id           = Column(String(64), unique=True, nullable=False, index=True)
    execution_id          = Column(String(64), nullable=True, index=True)
    requesting_user_id    = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    requesting_username   = Column(String(60), nullable=False)
    requesting_role       = Column(String(20), nullable=False)
    proposed_action       = Column(String(60), nullable=False, index=True)
    validated_args_json   = Column(Text, nullable=False)
    summary               = Column(Text, nullable=False)
    status                = Column(String(30), default="pending", nullable=False, index=True)
    approving_user_id     = Column(Integer, ForeignKey("users.id"), nullable=True)
    approving_username    = Column(String(60), nullable=True)
    decision_note         = Column(Text, nullable=True)
    execution_result_json = Column(Text, nullable=True)
    created_at            = Column(DateTime, default=datetime.utcnow)
    expires_at            = Column(DateTime, nullable=False)
    decided_at            = Column(DateTime, nullable=True)
