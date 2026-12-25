"""
backend/models.py
SQLAlchemy ORM models for Chancellor Electronics.

Tables:
  - products     : Full product catalogue (mirrors products.csv)
  - stock_log    : Audit trail of stock changes
  - sales        : Sales transaction records
  - imei_registry: IMEI numbers (authenticated access only)
"""

from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from datetime import datetime
from backend.database import Base


class Product(Base):
    __tablename__ = "products"

    id              = Column(Integer, primary_key=True, index=True)
    category        = Column(String(50), nullable=False)
    brand           = Column(String(50), nullable=False, index=True)
    model           = Column(String(100), nullable=False, index=True)
    variant         = Column(String(50))
    color           = Column(String(50))
    condition       = Column(String(50))
    battery_health  = Column(String(10))          # e.g. "89%" or "N/A"
    pta_status      = Column(String(30))
    warranty        = Column(String(60))
    box_accessories = Column(String(80))
    price           = Column(Float, nullable=False)
    stock           = Column(Integer, default=0)
    notes           = Column(Text)
    created_at      = Column(DateTime, default=datetime.utcnow)
    updated_at      = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    stock_logs      = relationship("StockLog",    back_populates="product")
    sales           = relationship("Sale",         back_populates="product")
    imei_records    = relationship("IMEIRegistry", back_populates="product")


class StockLog(Base):
    __tablename__ = "stock_log"

    id          = Column(Integer, primary_key=True, index=True)
    product_id  = Column(Integer, ForeignKey("products.id"), nullable=False)
    change      = Column(Integer, nullable=False)   # +N = restock, -N = sold/removed
    reason      = Column(String(100))               # e.g. "Sale", "Restock", "Damaged"
    recorded_at = Column(DateTime, default=datetime.utcnow)

    product     = relationship("Product", back_populates="stock_logs")


class Sale(Base):
    __tablename__ = "sales"

    id           = Column(Integer, primary_key=True, index=True)
    product_id   = Column(Integer, ForeignKey("products.id"), nullable=False)
    quantity     = Column(Integer, default=1)
    sale_price   = Column(Float, nullable=False)    # actual price at time of sale
    customer_name= Column(String(100))
    sold_at      = Column(DateTime, default=datetime.utcnow)

    product      = relationship("Product", back_populates="sales")


class IMEIRegistry(Base):
    """
    IMEI data is restricted — never exposed via public API endpoints.
    Requires staff authentication (API key) to access.
    """
    __tablename__ = "imei_registry"

    id          = Column(Integer, primary_key=True, index=True)
    product_id  = Column(Integer, ForeignKey("products.id"), nullable=False)
    imei_number = Column(String(20), unique=True, nullable=False, index=True)
    status      = Column(String(20), default="available")  # available | sold | reserved
    registered_at = Column(DateTime, default=datetime.utcnow)

    product     = relationship("Product", back_populates="imei_records")
