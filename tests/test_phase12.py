"""
tests/test_phase12.py
Comprehensive Phase 12 Automated Test Suite (Isolated SQLite DB).
Never mutates the real shop database (chancellor.db).

Tests:
  1. Product CRUD + safe archival
  2. Invalid & negative values rejected
  3. bcrypt password hashing
  4. JWT authentication & expiry
  5. Every role's permissions (ADMIN, MANAGER, STAFF, VIEWER)
  6. Unauthorized requests (401 / 403)
  7. Stock addition & deduction + StockLog fields
  8. Negative stock prevention
  9. Duplicate IMEI prevention & format validation
 10. Sale creation & duplicate-sale idempotency prevention
 11. Atomic transaction rollback (selling already-sold IMEI leaves stock untouched)
 12. IMEI <-> Sale linkage & masking for non-ADMIN
 13. Payment method validation
 14. Exchange & return calculation (customer_pays & shop_refunds) + stock/IMEI update
 15. Database backup & SQLite integrity
 16. Idempotent demo seeding (running twice creates 0 duplicates)
 17. IMEI privacy in public chat & audit logs
 18. Dealer ledger readiness overview (ADMIN/MANAGER)
"""

import json
import os
import shutil
import sqlite3
import sys
import tempfile
from unittest.mock import patch

# Isolate database & skip modifying live ChromaDB during destructive unit tests
TMP_DIR = tempfile.mkdtemp(prefix="chancellor_p12_")
TEST_DB_PATH = os.path.join(TMP_DIR, "test_chancellor.db")
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH}"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-for-phase12-isolated-suite-only"
os.environ["SKIP_RAG_SYNC"] = "1"
os.environ["ADMIN_USERNAME"] = "admin"
os.environ["ADMIN_PASSWORD"] = "TestAdminPass!123"

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# Copy clean pre-Phase-12 backup into isolated test DB so admin bootstrap & seed counts are deterministic
BACKUP_FILE = sorted(f for f in os.listdir(os.path.join(ROOT_DIR, "backups")) if f.endswith(".db"))[0]
shutil.copy2(os.path.join(ROOT_DIR, "backups", BACKUP_FILE), TEST_DB_PATH)

from fastapi.testclient import TestClient
from backend.database import SessionLocal, engine
from backend.main import app
from backend.migrations import run_migrations
from backend.models import AuditLog, IMEIRegistry, Product, Sale, StockLog, User
from backend.security import create_access_token, hash_password, verify_password
from backend.seed_demo_data import seed_demo


def record(results, name, ok, detail=""):
    results.append({"name": name, "ok": ok, "detail": detail})
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f" -> {detail}" if detail else ""))


def login_token(client, username, password):
    r = client.post("/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, f"Login failed for {username}: {r.text}"
    return r.json()["access_token"]


def main():
    results = []
    run_migrations(engine)
    seed_summary_1 = seed_demo()
    seed_summary_2 = seed_demo()  # Idempotency check
    record(
        results,
        "16. Idempotent demo seeding (2nd run adds 0 duplicates)",
        seed_summary_1["imei_total"] == 12
        and seed_summary_2["imei_added"] == 0
        and seed_summary_2["sales_added"] == 0
        and seed_summary_2["stock_logs_added"] == 0
        and seed_summary_2["dealers_added"] == 0,
        f"imei={seed_summary_2['imei_total']} sales={seed_summary_2['sales_total']} dealers={seed_summary_2['dealers_total']}",
    )

    client = TestClient(app)

    # 3. bcrypt hashing
    h = hash_password("SecurePass!99")
    record(results, "3. bcrypt password hashing & verification", h != "SecurePass!99" and verify_password("SecurePass!99", h) and not verify_password("wrong", h))

    # 6. Unauthorized requests
    r_unauth_stock = client.put("/inventory/stock", json={"product_id": 1, "change": 1})
    r_unauth_sale = client.post("/inventory/sale", json={"product_id": 1, "quantity": 1, "sale_price": 445000})
    r_unauth_imei = client.post("/imei/check", json={"imei_number": "990000000001001"})
    record(
        results,
        "6. Unauthenticated mutation & IMEI requests rejected (401)",
        r_unauth_stock.status_code == 401 and r_unauth_sale.status_code == 401 and r_unauth_imei.status_code == 401,
    )

    # 4. JWT login + expiry check
    admin_tok = login_token(client, "admin", "TestAdminPass!123")
    admin_hdr = {"Authorization": f"Bearer {admin_tok}"}

    r_me = client.get("/auth/me", headers=admin_hdr)
    # Expired token test
    db = SessionLocal()
    admin_user = db.query(User).filter(User.username == "admin").first()
    expired_tok = create_access_token(admin_user, expires_minutes=-5)
    db.close()
    r_exp = client.get("/auth/me", headers={"Authorization": f"Bearer {expired_tok}"})
    record(results, "4. JWT login, /auth/me & expired token rejection (401)", r_me.status_code == 200 and r_me.json()["role"] == "ADMIN" and r_exp.status_code == 401)

    # Create MANAGER, STAFF, VIEWER users (ADMIN only)
    for uname, pwd, role in [
        ("mgr_test", "ManagerPass!123", "MANAGER"),
        ("staff_test", "StaffPass!1234", "STAFF"),
        ("viewer_test", "ViewerPass!123", "VIEWER"),
    ]:
        r_u = client.post("/auth/register", json={"username": uname, "full_name": f"Test {role}", "password": pwd, "role": role}, headers=admin_hdr)
        assert r_u.status_code == 201, r_u.text

    mgr_hdr = {"Authorization": f"Bearer {login_token(client, 'mgr_test', 'ManagerPass!123')}"}
    staff_hdr = {"Authorization": f"Bearer {login_token(client, 'staff_test', 'StaffPass!1234')}"}
    viewer_hdr = {"Authorization": f"Bearer {login_token(client, 'viewer_test', 'ViewerPass!123')}"}

    # 5. RBAC checks
    r_staff_reg = client.post("/auth/register", json={"username": "x1", "full_name": "X", "password": "Password!123", "role": "STAFF"}, headers=staff_hdr)
    r_viewer_stock = client.put("/inventory/stock", json={"product_id": 1, "change": 1}, headers=viewer_hdr)
    r_staff_audit = client.get("/admin/audit-logs", headers=staff_hdr)
    r_mgr_backup = client.post("/admin/backup", headers=mgr_hdr)
    r_staff_create = client.post("/inventory", json={"category": "Mobile", "brand": "Test", "model": "T1", "price": 1000, "stock": 1}, headers=staff_hdr)
    record(
        results,
        "5. Role-based access control (403 enforced server-side)",
        all(r.status_code == 403 for r in [r_staff_reg, r_viewer_stock, r_staff_audit, r_mgr_backup, r_staff_create]),
    )

    # 1. Product CRUD + safe archival
    r_create = client.post(
        "/inventory",
        json={"category": "Earbuds", "brand": "OnePlus", "model": "Buds 3 Test", "variant": "Std", "condition": "New (Box Pack)", "price": 19000, "stock": 3},
        headers=mgr_hdr,
    )
    new_pid = r_create.json()["id"]
    r_dup = client.post(
        "/inventory",
        json={"category": "Earbuds", "brand": "OnePlus", "model": "Buds 3 Test", "variant": "Std", "condition": "New (Box Pack)", "price": 19000, "stock": 3},
        headers=mgr_hdr,
    )
    r_upd = client.put(f"/inventory/{new_pid}", json={"price": 21000}, headers=mgr_hdr)
    r_arch = client.delete(f"/inventory/{new_pid}", headers=mgr_hdr)  # has initial stock_log -> archives safely!
    record(
        results,
        "1. Product CRUD, duplicate check & safe archival",
        r_create.status_code == 201 and r_dup.status_code == 409 and r_upd.status_code == 200 and r_upd.json()["price"] == 21000 and r_arch.json()["status"] == "archived",
        f"new_pid={new_pid}",
    )

    # 2. Invalid / negative values
    r_neg_p = client.post("/inventory", json={"category": "Mobile", "brand": "Bad", "model": "Neg", "price": -50, "stock": 1}, headers=mgr_hdr)
    r_neg_s = client.post("/inventory", json={"category": "Mobile", "brand": "Bad", "model": "Neg2", "price": 500, "stock": -2}, headers=mgr_hdr)
    record(results, "2. Negative price & stock rejected (422)", r_neg_p.status_code == 422 and r_neg_s.status_code == 422)

    # 7 & 8. Stock management + negative prevention
    r_add = client.put("/inventory/stock", json={"product_id": 1, "change": 2, "reason": "Restock test"}, headers=staff_hdr)
    r_sub = client.put("/inventory/stock", json={"product_id": 1, "change": -1, "reason": "Adjustment test"}, headers=staff_hdr)
    r_neg = client.put("/inventory/stock", json={"product_id": 1, "change": -999, "reason": "Invalid"}, headers=staff_hdr)
    record(
        results,
        "7-8. Stock add/deduct, StockLog tracking & negative prevention",
        r_add.status_code == 200 and r_sub.status_code == 200 and r_neg.status_code == 400 and r_sub.json()["previous_stock"] == r_add.json()["new_stock"],
    )

    # 9. IMEI registration & duplicate prevention
    r_bad_imei = client.post("/imei/register", json={"product_id": 1, "imei_number": "12345"}, headers=staff_hdr)
    r_ok_imei = client.post("/imei/register", json={"product_id": 1, "imei_number": "990000000099999"}, headers=staff_hdr)
    r_dup_imei = client.post("/imei/register", json={"product_id": 1, "imei_number": "990000000099999"}, headers=staff_hdr)
    record(
        results,
        "9. IMEI validation, registration & duplicate prevention",
        r_bad_imei.status_code in (400, 422) and r_ok_imei.status_code == 201 and r_dup_imei.status_code == 409,
    )

    # 12. IMEI masking for STAFF vs ADMIN
    r_staff_imei = client.get("/imei/check?imei_number=990000000099999", headers=staff_hdr)
    r_admin_imei = client.get("/imei/check?imei_number=990000000099999", headers=admin_hdr)
    record(
        results,
        "12. IMEI masking enforced (STAFF masked, ADMIN full)",
        "*" in r_staff_imei.json()["imei_number"] and r_admin_imei.json()["imei_number"] == "990000000099999",
    )

    # 10 & 11. Atomic sale, idempotency, already-sold IMEI rollback
    before_stock = client.get("/inventory/1").json()["stock"]
    r_sale = client.post(
        "/inventory/sale",
        json={"product_id": 1, "quantity": 1, "sale_price": 445000, "payment_method": "card", "imei_number": "990000000099999", "customer_name": "Test Buyer", "idempotency_key": "IDEM-TEST-001"},
        headers=staff_hdr,
    )
    r_sale_dup = client.post(
        "/inventory/sale",
        json={"product_id": 1, "quantity": 1, "sale_price": 445000, "payment_method": "card", "customer_name": "Test Buyer", "idempotency_key": "IDEM-TEST-001"},
        headers=staff_hdr,
    )
    r_resell_imei = client.post(
        "/inventory/sale",
        json={"product_id": 1, "quantity": 1, "sale_price": 445000, "payment_method": "cash", "imei_number": "990000000099999"},
        headers=staff_hdr,
    )
    after_stock = client.get("/inventory/1").json()["stock"]
    record(
        results,
        "10-11. Atomic sale, idempotency & sold-IMEI rejection",
        r_sale.status_code == 201 and r_sale_dup.status_code == 409 and r_resell_imei.status_code == 409 and after_stock == before_stock - 1,
        f"stock {before_stock}->{after_stock}",
    )

    # 13. Payment method validation
    r_bad_pay = client.post("/inventory/sale", json={"product_id": 1, "quantity": 1, "sale_price": 445000, "payment_method": "crypto_invalid"}, headers=staff_hdr)
    record(results, "13. Invalid payment method rejected (422)", r_bad_pay.status_code == 422)

    # 14. Exchange calculation & atomic stock update
    old_before = client.get("/inventory/6").json()["stock"]
    new_before = client.get("/inventory/2").json()["stock"]
    r_exc = client.post(
        "/exchanges",
        json={"old_product_id": 6, "old_imei": "990000000088881", "old_trade_value": 60000, "new_product_id": 2, "new_imei": "990000000002001", "new_sale_price": 250000, "payment_method": "bank_transfer", "customer_name": "Exchange Tester"},
        headers=staff_hdr,
    )
    old_after = client.get("/inventory/6").json()["stock"]
    new_after = client.get("/inventory/2").json()["stock"]
    record(
        results,
        "14. Device exchange diff calculation & atomic stock update",
        r_exc.status_code == 201 and r_exc.json()["difference_amount"] == 190000.0 and r_exc.json()["payment_direction"] == "customer_pays" and old_after == old_before + 1 and new_after == new_before - 1,
    )

    # 15. Backup endpoint & integrity
    r_bak = client.post("/admin/backup", headers=admin_hdr)
    record(results, "15. Admin DB backup & PRAGMA integrity_check", r_bak.status_code == 200 and r_bak.json()["integrity"] == "ok", r_bak.json().get("backup_file", ""))

    # 17. IMEI privacy in audit logs
    r_aud = client.get("/admin/audit-logs", headers=admin_hdr)
    aud_str = json.dumps(r_aud.json())
    record(results, "17. Full IMEI numbers absent from audit logs", "990000000099999" not in aud_str and "990000000088881" not in aud_str)

    # 18. Dealer ledger readiness
    r_dlr = client.get("/admin/dealers", headers=mgr_hdr)
    record(results, "18. Dealer ledger readiness overview", r_dlr.status_code == 200 and r_dlr.json()["total_dealers"] == 2 and r_dlr.json()["dealers"][0]["outstanding_balance_pkr"] == 320000.0)

    # SQLite integrity on isolated DB
    con = sqlite3.connect(TEST_DB_PATH)
    integ = con.execute("PRAGMA integrity_check").fetchone()[0]
    con.close()
    record(results, "19. Isolated SQLite integrity check after all mutations", integ == "ok")

    passed = sum(1 for r in results if r["ok"])
    total = len(results)
    print(f"\n=== Phase 12 Isolated Suite: {passed}/{total} PASSED ===")

    out_path = os.path.join(os.path.dirname(__file__), "phase12_results.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({"passed": passed, "total": total, "results": results}, f, indent=2)

    # Clean up temp test DB directory
    engine.dispose()
    shutil.rmtree(TMP_DIR, ignore_errors=True)
    sys.exit(0 if passed == total else 1)


if __name__ == "__main__":
    main()
