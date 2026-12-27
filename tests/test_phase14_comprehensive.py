"""
Phase 14 Comprehensive Verification Suite (Isolated Temp DB):
- Section 3: Complete Backend API Endpoint Testing (valid, invalid, missing, unauthorized)
- Section 4: Database Integrity, Schema, Constraints & Transaction Rollback Testing
- Section 9: Security Audit (JWT tampering, expiry, SQLi resistance, rate limit, privacy)
- Read-only audit of real working chancellor.db (never mutates real DB)
"""

import os
import sys
import shutil
import sqlite3
import tempfile
import uuid
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

TMP_DIR = tempfile.mkdtemp(prefix="chancellor_p14_")
TEST_DB = os.path.join(TMP_DIR, "test_p14.db")
REAL_DB = os.path.join(ROOT, "chancellor.db")
shutil.copy2(REAL_DB, TEST_DB)

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB}"
os.environ["JWT_SECRET_KEY"] = "phase14-isolated-test-secret-key-at-least-32-chars"
os.environ["ADMIN_USERNAME"] = "p14_admin"
os.environ["ADMIN_PASSWORD"] = "P14AdminPass!99"
os.environ["LOGIN_RATE_LIMIT_MAX"] = "5"
os.environ["LOGIN_RATE_LIMIT_WINDOW_SEC"] = "60"

import jwt
from fastapi.testclient import TestClient

from backend.main import app
from backend.database import SessionLocal
from backend.migrations import run_migrations
from backend.models import Exchange, IMEIRegistry, Product, Sale, StockLog, User
from backend.security import JWT_ALGORITHM, JWT_SECRET_KEY, hash_password

run_migrations()

results = []


def record(section: str, name: str, passed: bool, detail: str = ""):
    results.append((section, name, passed, detail))
    status = "PASS" if passed else "FAIL"
    print(f"  [{status}] ({section}) {name}" + (f" -> {detail}" if detail else ""))


def login_token(client: TestClient, username: str, password: str) -> str:
    r = client.post("/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, f"Login failed for {username}: {r.status_code} {r.text}"
    return r.json()["access_token"]


def main():
    # 1. Read-only audit of real working chancellor.db
    print("\n=== Section 4A: Real Working DB Read-Only Audit ===")
    real_conn = sqlite3.connect(f"file:{REAL_DB}?mode=ro", uri=True)
    try:
        ic = real_conn.execute("PRAGMA integrity_check;").fetchone()[0]
        fk = real_conn.execute("PRAGMA foreign_key_check;").fetchall()
        p_cnt = real_conn.execute("SELECT COUNT(*) FROM products;").fetchone()[0]
        s_cnt = real_conn.execute("SELECT COUNT(*) FROM sales;").fetchone()[0]
        i_cnt = real_conn.execute("SELECT COUNT(*) FROM imei_registry;").fetchone()[0]
        d_cnt = real_conn.execute("SELECT COUNT(*) FROM dealers;").fetchone()[0]
        record("DB-Real", "Real chancellor.db PRAGMA integrity_check & FK check", ic == "ok" and len(fk) == 0,
               f"integrity={ic}, fk_errors={len(fk)}, products={p_cnt}, demo_sales={s_cnt}, demo_imei={i_cnt}, demo_dealers={d_cnt}")
    finally:
        real_conn.close()

    # Seed isolated test users for all 4 roles
    db = SessionLocal()
    try:
        for uname, fname, role, pwd in [
            ("p14_admin", "P14 Admin", "ADMIN", "P14AdminPass!99"),
            ("p14_manager", "P14 Manager", "MANAGER", "P14ManagerPass!99"),
            ("p14_staff", "P14 Staff", "STAFF", "P14StaffPass!99"),
            ("p14_viewer", "P14 Viewer", "VIEWER", "P14ViewerPass!99"),
        ]:
            if not db.query(User).filter(User.username == uname).first():
                db.add(User(username=uname, full_name=fname, role=role, password_hash=hash_password(pwd), is_active=True))
        db.commit()
    finally:
        db.close()

    client = TestClient(app)

    # 2. System Endpoints
    print("\n=== Section 3A: System Endpoints ===")
    r_h = client.get("/health")
    r_ms = client.get("/model/status")
    r_mi = client.get("/model/info")
    r_root = client.get("/")
    record("API-System", "GET /health, /model/status, /model/info, /",
           r_h.status_code == 200 and r_ms.status_code == 200 and r_mi.status_code == 200 and r_root.status_code == 200,
           f"health={r_h.json().get('status')}, model_info={r_mi.json().get('primary_model', {}).get('model_name')}")

    # 3. Authentication & Security
    print("\n=== Section 3B & 9: Auth, JWT Security & SQLi ===")
    tok_admin = login_token(client, "p14_admin", "P14AdminPass!99")
    tok_mgr = login_token(client, "p14_manager", "P14ManagerPass!99")
    tok_staff = login_token(client, "p14_staff", "P14StaffPass!99")
    tok_viewer = login_token(client, "p14_viewer", "P14ViewerPass!99")

    h_admin = {"Authorization": f"Bearer {tok_admin}"}
    h_mgr = {"Authorization": f"Bearer {tok_mgr}"}
    h_staff = {"Authorization": f"Bearer {tok_staff}"}
    h_viewer = {"Authorization": f"Bearer {tok_viewer}"}

    # /auth/me
    r_me = client.get("/auth/me", headers=h_admin)
    record("API-Auth", "GET /auth/me returns profile", r_me.status_code == 200 and r_me.json()["username"] == "p14_admin")

    # Tampered JWT & Expired JWT
    tampered = tok_admin[:-4] + "XXXX"
    expired = jwt.encode(
        {"sub": "p14_admin", "role": "ADMIN", "exp": datetime.now(timezone.utc) - timedelta(minutes=5)},
        JWT_SECRET_KEY,
        algorithm=JWT_ALGORITHM,
    )
    r_tamp = client.get("/auth/me", headers={"Authorization": f"Bearer {tampered}"})
    r_exp = client.get("/auth/me", headers={"Authorization": f"Bearer {expired}"})
    r_mal = client.get("/auth/me", headers={"Authorization": "Basic dXNlcjpwYXNz"})
    record("Security-JWT", "Tampered, expired & malformed JWT rejected (401)",
           r_tamp.status_code == 401 and r_exp.status_code == 401 and r_mal.status_code == 401,
           f"codes={[r_tamp.status_code, r_exp.status_code, r_mal.status_code]}")

    # Change password & restore
    r_cp = client.post("/auth/change-password", headers=h_viewer, json={
        "current_password": "P14ViewerPass!99",
        "new_password": "NewViewerPass!99",
    })
    tok_viewer_new = login_token(client, "p14_viewer", "NewViewerPass!99")
    r_cp_back = client.post("/auth/change-password", headers={"Authorization": f"Bearer {tok_viewer_new}"}, json={
        "current_password": "NewViewerPass!99",
        "new_password": "P14ViewerPass!99",
    })
    record("API-Auth", "POST /auth/change-password updates & verifies new hash",
           r_cp.status_code == 200 and r_cp_back.status_code == 200)

    # SQL Injection attempts on search/brand/login
    r_sqli1 = client.get("/inventory", params={"brand": "Apple' OR '1'='1"})
    r_sqli2 = client.post("/auth/login", json={"username": "admin' OR 1=1--", "password": "wrongpassword123"})
    record("Security-SQLi", "SQL injection payloads safely parameterized",
           r_sqli1.status_code == 200 and len(r_sqli1.json()["products"]) == 0 and r_sqli2.status_code in (401, 422, 429),
           f"sqli1={r_sqli1.status_code}/{len(r_sqli1.json()['products'])}, sqli2={r_sqli2.status_code}")

    # 4. Inventory & Stock Rollback
    print("\n=== Section 3C & 4B: Inventory CRUD & Stock Rollback ===")
    r_inv = client.get("/inventory", params={"brand": "Apple", "in_stock": True})
    r_404 = client.get("/inventory/999999")
    r_neg = client.post("/inventory", headers=h_admin, json={
        "category": "Mobile", "brand": "Apple", "model": "Bad Price", "price": -100, "stock": 1
    })
    record("API-Inventory", "Filter in-stock Apple, 404 on unknown ID, 422 on negative price",
           r_inv.status_code == 200 and r_404.status_code == 404 and r_neg.status_code == 422)

    # Negative stock prevention rollback check
    db = SessionLocal()
    before_stock = db.query(Product).filter(Product.id == 1).first().stock
    before_logs = db.query(StockLog).filter(StockLog.product_id == 1).count()
    db.close()

    r_neg_stk = client.put("/inventory/stock", headers=h_admin, json={
        "product_id": 1, "change_amount": -(before_stock + 50), "reason": "Negative test"
    })
    db = SessionLocal()
    after_stock = db.query(Product).filter(Product.id == 1).first().stock
    after_logs = db.query(StockLog).filter(StockLog.product_id == 1).count()
    db.close()
    record("DB-Rollback", "Negative stock adjustment rejected & leaves zero partial StockLog",
           r_neg_stk.status_code in (400, 422) and after_stock == before_stock and after_logs == before_logs,
           f"stock={before_stock}->{after_stock}, logs={before_logs}->{after_logs}")

    # 5. Sales, IMEI Linkage, Idempotency & Rollback
    print("\n=== Section 3D & 4C: Sales, IMEI & Transaction Rollback ===")
    # Sale with insufficient stock -> rollback
    r_insuff = client.post("/inventory/sale", headers=h_staff, json={
        "product_id": 1, "quantity": 999, "unit_price": 445000,
        "payment_method": "cash", "idempotency_key": str(uuid.uuid4())
    })
    # Sale with invalid/nonexistent IMEI -> rollback
    db = SessionLocal()
    sales_before = db.query(Sale).count()
    stock_before = db.query(Product).filter(Product.id == 1).first().stock
    db.close()

    r_bad_imei = client.post("/inventory/sale", headers=h_staff, json={
        "product_id": 1, "quantity": 1, "unit_price": 445000,
        "imei_number": "111122223333444",  # not registered
        "payment_method": "cash", "idempotency_key": str(uuid.uuid4())
    })
    db = SessionLocal()
    sales_after = db.query(Sale).count()
    stock_after = db.query(Product).filter(Product.id == 1).first().stock
    db.close()
    record("DB-Rollback", "Failed sale (insufficient stock / unregistered IMEI) rolls back completely",
           r_insuff.status_code in (400, 422) and r_bad_imei.status_code in (400, 404, 422)
           and sales_after == sales_before and stock_after == stock_before,
           f"sales={sales_before}->{sales_after}, stock={stock_before}->{stock_after}")

    # Register valid IMEI, record atomic sale with idempotency, retry same key
    test_imei = "990011223344556"
    r_reg = client.post("/imei/register", headers=h_staff, json={
        "imei_number": test_imei, "product_id": 1, "notes": "P14 test device"
    })
    r_dup_imei = client.post("/imei/register", headers=h_staff, json={
        "imei_number": test_imei, "product_id": 1
    })
    r_bad_fmt = client.post("/imei/register", headers=h_staff, json={
        "imei_number": "12345abc", "product_id": 1
    })
    record("API-IMEI", "Register valid 15-digit IMEI, reject duplicate & invalid format",
           r_reg.status_code == 201 and r_dup_imei.status_code in (400, 409, 422) and r_bad_fmt.status_code == 422)

    idem = str(uuid.uuid4())
    r_sale1 = client.post("/inventory/sale", headers=h_staff, json={
        "product_id": 1, "quantity": 1, "sale_price": 445000,
        "imei_number": test_imei, "payment_method": "cash",
        "customer_name": "P14 Test Buyer", "idempotency_key": idem
    })
    r_sale_dup = client.post("/inventory/sale", headers=h_staff, json={
        "product_id": 1, "quantity": 1, "sale_price": 445000,
        "imei_number": test_imei, "payment_method": "cash",
        "customer_name": "P14 Test Buyer", "idempotency_key": idem
    })
    db = SessionLocal()
    stock_post_sale = db.query(Product).filter(Product.id == 1).first().stock
    imei_rec = db.query(IMEIRegistry).filter(IMEIRegistry.imei_number == test_imei).first()
    db.close()
    sale_id = r_sale1.json().get("sale_id")
    record("API-Sales", "Atomic sale + IMEI sold linkage + idempotency key prevents double deduction",
           r_sale1.status_code == 201 and r_sale_dup.status_code == 409
           and sale_id is not None
           and stock_post_sale == stock_before - 1
           and imei_rec is not None and imei_rec.status == "sold",
           f"sale_id={sale_id}, dup_status={r_sale_dup.status_code}, stock={stock_before}->{stock_post_sale}, imei_status={imei_rec.status}")

    # Sales history & detail (GET /sales & /sales/{id} -> STAFF, GET /sales/history -> MANAGER+)
    r_sl = client.get("/sales", headers=h_staff)
    r_sh = client.get("/sales/history", headers=h_mgr)
    r_sd = client.get(f"/sales/{sale_id}", headers=h_staff)
    record("API-Sales", "GET /sales, /sales/history & GET /sales/{id}",
           r_sl.status_code == 200 and r_sh.status_code == 200 and r_sd.status_code == 200 and r_sd.json()["sale_id"] == sale_id)

    # 6. Exchanges & Failed Exchange Rollback
    print("\n=== Section 3E & 4D: Exchanges & Rollback ===")
    db = SessionLocal()
    ex_before = db.query(Exchange).count()
    # Find out-of-stock product id=7 (iPhone 15 Plus, stock=0)
    oos_p = db.query(Product).filter(Product.stock == 0).first()
    oos_id = oos_p.id if oos_p else 7
    db.close()

    r_ex_fail = client.post("/exchanges", headers=h_staff, json={
        "old_product_id": 3,
        "old_imei": "990088776655441",
        "old_trade_value": 100000,
        "new_product_id": oos_id,
        "new_sale_price": 280000,
        "payment_method": "cash",
    })
    db = SessionLocal()
    ex_after_fail = db.query(Exchange).count()
    old_imei_row = db.query(IMEIRegistry).filter(IMEIRegistry.imei_number == "990088776655441").first()
    db.close()
    record("DB-Rollback", "Failed exchange (new device out of stock) rolls back completely",
           r_ex_fail.status_code in (400, 422) and ex_after_fail == ex_before and old_imei_row is None)

    r_ex_ok = client.post("/exchanges", headers=h_staff, json={
        "old_product_id": 3,
        "old_imei": "990088776655441",
        "old_trade_value": 100000,
        "new_product_id": 2,
        "new_sale_price": 360000,
        "payment_method": "cash",
        "customer_name": "P14 Exchange Customer",
    })
    r_ex_list = client.get("/exchanges", headers=h_staff)
    record("API-Exchanges", "Valid exchange creates record, calculates difference, and lists in GET /exchanges",
           r_ex_ok.status_code == 201 and r_ex_list.status_code == 200 and len(r_ex_list.json().get("exchanges", [])) >= 1,
           f"diff={r_ex_ok.json().get('difference_amount') if r_ex_ok.status_code == 201 else r_ex_ok.text}")

    # 7. Admin, Audit Logs, Dealers & Rate Limit
    print("\n=== Section 3F & 9: Admin, Backup & Rate Limit ===")
    r_audit = client.get("/admin/audit-logs", headers=h_admin)
    r_dealers = client.get("/admin/dealers", headers=h_mgr)
    r_users = client.get("/auth/users", headers=h_admin)
    r_bkp = client.post("/admin/backup", headers=h_admin)
    audit_text = r_audit.text
    record("API-Admin", "Audit logs, dealers, users, and DB backup succeed; raw IMEI absent from audit logs",
           r_audit.status_code == 200 and r_dealers.status_code == 200 and r_users.status_code == 200
           and r_bkp.status_code == 200 and test_imei not in audit_text)

    # Final isolated DB integrity
    iso_conn = sqlite3.connect(TEST_DB)
    ic_iso = iso_conn.execute("PRAGMA integrity_check;").fetchone()[0]
    fk_iso = iso_conn.execute("PRAGMA foreign_key_check;").fetchall()
    iso_conn.close()
    record("DB-Integrity", "Isolated DB PRAGMA integrity_check & foreign_key_check after all tests",
           ic_iso == "ok" and len(fk_iso) == 0)

    # Rate limit check (6th bad attempt)
    rl_codes = [
        client.post("/auth/login", json={"username": "p14_staff", "password": "wrong"}).status_code
        for _ in range(6)
    ]
    record("Security-RateLimit", "Login rate limiter returns 429 after max failed attempts",
           429 in rl_codes, f"codes={rl_codes}")

    passed = sum(1 for _, _, p, _ in results if p)
    total = len(results)
    print(f"\n=== Phase 14 Comprehensive API/DB/Security Suite: {passed}/{total} PASSED ===")
    if passed != total:
        sys.exit(1)


if __name__ == "__main__":
    try:
        main()
    finally:
        try:
            shutil.rmtree(TMP_DIR, ignore_errors=True)
        except Exception:
            pass
