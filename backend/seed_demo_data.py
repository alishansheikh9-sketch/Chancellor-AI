"""
backend/seed_demo_data.py
Idempotent Phase 12 Demonstration Data Seeder.

Populates (ONLY if missing — safe to run repeatedly):
  - Initial ADMIN user (credentials read from env ADMIN_USERNAME / ADMIN_PASSWORD;
    defaults only generated for local demo if absent — never hardcoded in frontend)
  - 12 fictional IMEI records (available, reserved, sold, returned)
  - 2 fictional completed sales linked to sold IMEIs
  - Initial stock_log baseline entries for products with no log yet
  - 2 fictional Saddar Market dealers (ledger readiness demo)

All IMEI values are purely fictional demonstration identifiers.
"""

import os
import sys

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from backend.database import SessionLocal, engine
from backend.migrations import run_migrations
from backend.models import Dealer, DealerPayment, DealerPurchase, IMEIRegistry, Product, Sale, StockLog, User
from backend.security import hash_password

FICTIONAL_IMEIS = [
    # (product_id, fictional_imei, status)
    (1, "990000000001001", "available"),
    (1, "990000000001002", "available"),
    (2, "990000000002001", "available"),
    (2, "990000000002002", "reserved"),
    (3, "990000000003001", "available"),
    (4, "990000000004001", "available"),
    (4, "990000000004002", "sold"),
    (5, "990000000005001", "available"),
    (6, "990000000006001", "returned"),
    (8, "990000000008001", "available"),
    (8, "990000000008002", "sold"),
    (9, "990000000009001", "available"),
]


def seed_demo(target_session=None):
    run_migrations(engine if target_session is None else target_session.get_bind())
    db = target_session or SessionLocal()
    owns_session = target_session is None

    try:
        # 1. Bootstrap initial admin user if no users exist (credentials from env)
        if db.query(User).filter(User.role == "ADMIN").count() == 0:
            admin_user = os.getenv("ADMIN_USERNAME", "admin")
            admin_pass = os.getenv("ADMIN_PASSWORD", "ChangeMeAdmin!2026")
            db.add(User(
                username=admin_user,
                full_name="Chancellor Admin",
                password_hash=hash_password(admin_pass),
                role="ADMIN",
                is_active=True,
            ))
            db.flush()
            print(f"[SeedDemo] Created initial ADMIN account: username='{admin_user}' (change password after login).")

        # 2. Seed fictional IMEIs idempotently
        imei_added = 0
        for pid, imei_val, status_val in FICTIONAL_IMEIS:
            if not db.query(Product).filter(Product.id == pid).first():
                continue
            if not db.query(IMEIRegistry).filter(IMEIRegistry.imei_number == imei_val).first():
                db.add(IMEIRegistry(product_id=pid, imei_number=imei_val, status=status_val))
                imei_added += 1
        db.flush()

        # 3. Seed 2 fictional completed sales (idempotency keyed)
        admin = db.query(User).filter(User.role == "ADMIN").first()
        sample_sales = [
            ("DEMO-SALE-001", 4, "990000000004002", 115000.0, "cash", "Walk-in Demo Customer A"),
            ("DEMO-SALE-002", 8, "990000000008002", 385000.0, "bank_transfer", "Walk-in Demo Customer B"),
        ]
        sales_added = 0
        for idem_key, pid, imei_val, price, method, cust in sample_sales:
            if db.query(Sale).filter(Sale.idempotency_key == idem_key).first():
                continue
            if not db.query(Product).filter(Product.id == pid).first():
                continue
            s = Sale(
                product_id=pid,
                quantity=1,
                unit_price=price,
                sale_price=price,
                total_amount=price,
                payment_method=method,
                payment_status="paid",
                imei_number=imei_val,
                customer_name=cust,
                staff_user_id=admin.id if admin else None,
                idempotency_key=idem_key,
            )
            db.add(s)
            db.flush()
            rec = db.query(IMEIRegistry).filter(IMEIRegistry.imei_number == imei_val).first()
            if rec:
                rec.sale_id = s.id
                rec.status = "sold"
            sales_added += 1

        # 4. Seed baseline stock_log records only if table is empty
        logs_added = 0
        if db.query(StockLog).count() == 0:
            for p in db.query(Product).order_by(Product.id).all():
                db.add(StockLog(
                    product_id=p.id,
                    previous_stock=0,
                    new_stock=p.stock,
                    change=p.stock,
                    reason="Initial inventory baseline (Phase 12 seed)",
                    staff_user_id=admin.id if admin else None,
                ))
                logs_added += 1

        # 5. Seed 2 fictional Saddar dealers (ledger readiness)
        dealers_added = 0
        if db.query(Dealer).count() == 0:
            d1 = Dealer(name="Saddar Demo Wholesale Traders", contact="0300-0000001", market_area="Star City Mall, Saddar")
            d2 = Dealer(name="Karachi Mobile Imports (Demo)", contact="0300-0000002", market_area="Amma Tower, Saddar")
            db.add_all([d1, d2])
            db.flush()
            db.add(DealerPurchase(
                dealer_id=d1.id, product_id=1, description="Demo batch - iPhone 15 Pro Max",
                quantity=2, total_cost=820000.0, is_shared_purchase=True,
                partner_share_ratio=0.5, partner_contribution=410000.0,
            ))
            db.add(DealerPayment(dealer_id=d1.id, amount=500000.0, payment_method="bank_transfer", reference="DEMO-PAY-001"))
            dealers_added = 2

        db.commit()
        summary = {
            "products_total": db.query(Product).count(),
            "imei_added": imei_added,
            "imei_total": db.query(IMEIRegistry).count(),
            "sales_added": sales_added,
            "sales_total": db.query(Sale).count(),
            "stock_logs_added": logs_added,
            "stock_logs_total": db.query(StockLog).count(),
            "dealers_added": dealers_added,
            "dealers_total": db.query(Dealer).count(),
            "users_total": db.query(User).count(),
        }
        print("[SeedDemo] Complete:", summary)
        return summary
    finally:
        if owns_session:
            db.close()


if __name__ == "__main__":
    seed_demo()
