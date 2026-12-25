"""
backend/migrations.py
Safe, idempotent SQLite schema migration helper (Phase 12).
Never drops tables or deletes existing rows. Adds new tables and missing columns only.
"""

import os
import sys

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from sqlalchemy import inspect, text
from backend.database import Base, engine
import backend.models  # noqa: F401  (register all ORM models)

COLUMN_MIGRATIONS = [
    ("products", "is_archived", "BOOLEAN NOT NULL DEFAULT 0"),
    ("stock_log", "previous_stock", "INTEGER"),
    ("stock_log", "new_stock", "INTEGER"),
    ("stock_log", "staff_user_id", "INTEGER"),
    ("sales", "unit_price", "FLOAT"),
    ("sales", "total_amount", "FLOAT"),
    ("sales", "payment_method", "VARCHAR(40) DEFAULT 'cash'"),
    ("sales", "payment_status", "VARCHAR(30) DEFAULT 'paid'"),
    ("sales", "imei_number", "VARCHAR(20)"),
    ("sales", "staff_user_id", "INTEGER"),
    ("sales", "idempotency_key", "VARCHAR(100)"),
    ("imei_registry", "sale_id", "INTEGER"),
    ("imei_registry", "updated_at", "DATETIME"),
]


def run_migrations(target_engine=None):
    eng = target_engine or engine
    # 1. Create any new tables
    Base.metadata.create_all(bind=eng)

    # 2. Safely add missing columns on existing SQLite tables
    inspector = inspect(eng)
    existing_tables = set(inspector.get_table_names())

    with eng.begin() as conn:
        for table, col_name, col_ddl in COLUMN_MIGRATIONS:
            if table not in existing_tables:
                continue
            existing_cols = {c["name"] for c in inspector.get_columns(table)}
            if col_name not in existing_cols:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {col_name} {col_ddl}"))

        # Ensure unique index on sales.idempotency_key when column exists
        if "sales" in existing_tables:
            conn.execute(
                text("CREATE UNIQUE INDEX IF NOT EXISTS ix_sales_idempotency_key ON sales (idempotency_key)")
            )


if __name__ == "__main__":
    run_migrations()
    print("[Migrations] Schema verified and up to date.")
