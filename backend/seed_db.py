"""
backend/seed_db.py
Seeds the SQLite database from dataset/products.csv.
Run once after first setup:
    python backend/seed_db.py
"""

import sys
import os
import csv

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.database import engine, SessionLocal
from backend.models import Base, Product

CSV_PATH = os.path.join(os.path.dirname(__file__), "..", "dataset", "products.csv")


def seed():
    # Create tables if they don't exist
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        existing = db.query(Product).count()
        if existing > 0:
            print(f"[Seed] Database already has {existing} products. Skipping seed.")
            print("[Seed] To re-seed, delete 'chancellor.db' and run again.")
            return

        print(f"[Seed] Reading products from: {CSV_PATH}")
        with open(CSV_PATH, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            products = []
            for row in reader:
                products.append(Product(
                    id             = int(row["product_id"]),
                    category       = row["category"],
                    brand          = row["brand"],
                    model          = row["model"],
                    variant        = row["variant"],
                    color          = row["color"],
                    condition      = row["condition"],
                    battery_health = row["battery_health"],
                    pta_status     = row["pta_status"],
                    warranty       = row["warranty"],
                    box_accessories= row["box_accessories"],
                    price          = float(row["price"]),
                    stock          = int(row["stock"]),
                    notes          = row["notes"],
                ))
            db.bulk_save_objects(products)
            db.commit()
            print(f"[Seed] Successfully seeded {len(products)} products into chancellor.db")

        # Print summary
        print("\n--- Seeded Products ---")
        for p in db.query(Product).order_by(Product.id).all():
            print(f"  [{p.id:02d}] {p.brand} {p.model} | Rs. {p.price:,.0f} | Stock: {p.stock}")
        print("-" * 40)

    finally:
        db.close()


if __name__ == "__main__":
    seed()
