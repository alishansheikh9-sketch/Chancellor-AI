"""
backend/init_production_db.py
Clean Production Database Initializer for Chancellor AI:
  - Initializes all SQLAlchemy tables & migrations.
  - Seeds the 23 catalog products from dataset/products.csv if products table is empty.
  - Creates the initial ADMIN user ONLY from ADMIN_USERNAME & ADMIN_PASSWORD environment variables
    (never uses hardcoded passwords or fictional demo sales/IMEIs/dealers).
"""

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.database import SessionLocal
from backend.migrations import run_migrations
from backend.models import User
from backend.security import hash_password
from backend.seed_db import seed as seed_products


def init_production():
    seed_products()
    run_migrations()

    admin_user = os.getenv("ADMIN_USERNAME", "").strip()
    admin_pass = os.getenv("ADMIN_PASSWORD", "").strip()
    if not admin_user or not admin_pass or "replace-with" in admin_pass.lower():
        print("[InitProd] Skipping admin creation: set strong ADMIN_USERNAME and ADMIN_PASSWORD env vars.")
        return

    if len(admin_pass) < 8:
        raise ValueError("ADMIN_PASSWORD must be at least 8 characters.")

    db = SessionLocal()
    try:
        existing = db.query(User).filter(User.username == admin_user).first()
        if existing:
            print(f"[InitProd] Admin user '{admin_user}' already exists.")
            return
        db.add(
            User(
                username=admin_user,
                full_name="Store Administrator",
                role="ADMIN",
                password_hash=hash_password(admin_pass),
                is_active=True,
            )
        )
        db.commit()
        print(f"[InitProd] Created production ADMIN user '{admin_user}'.")
    finally:
        db.close()


if __name__ == "__main__":
    init_production()
