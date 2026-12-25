"""
tests/test_phase12_rbac_spotcheck.py
Verifies the full server-side RBAC matrix (ADMIN, MANAGER, STAFF, VIEWER, ANON),
login rate limiting, and IMEI masking against an isolated copy of the backup DB.
"""

import os
import shutil
import sys
import tempfile

TMP = tempfile.mkdtemp(prefix="chancellor_rbac_")
DB = os.path.join(TMP, "rbac.db")
ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
shutil.copy2(os.path.join(ROOT_DIR, "backups", "chancellor_backup_20261225_180425.db"), DB)

os.environ["DATABASE_URL"] = f"sqlite:///{DB}"
os.environ["JWT_SECRET_KEY"] = "rbac-spotcheck-secret-key-2026-min-32-bytes-ok"
os.environ["SKIP_RAG_SYNC"] = "1"
os.environ["LOGIN_RATE_LIMIT_MAX"] = "3"
os.environ["ADMIN_USERNAME"] = "admin"
os.environ["ADMIN_PASSWORD"] = "AdminSpot!123"

if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from fastapi.testclient import TestClient
from backend.database import engine
from backend.main import app
from backend.seed_demo_data import seed_demo


def main():
    seed_demo()
    c = TestClient(app)

    def tok(u, p):
        r = c.post("/auth/login", json={"username": u, "password": p})
        assert r.status_code == 200, (u, r.status_code, r.text)
        t = r.json()["access_token"]
        return {"Authorization": f"Bearer {t}"}

    ah = tok("admin", "AdminSpot!123")
    for u, p, role in [("mgr", "MgrSpot!1234", "MANAGER"), ("stf", "StfSpot!1234", "STAFF"), ("vwr", "VwrSpot!1234", "VIEWER")]:
        assert c.post("/auth/register", json={"username": u, "full_name": role, "password": p, "role": role}, headers=ah).status_code == 201
    mh, sh, vh = tok("mgr", "MgrSpot!1234"), tok("stf", "StfSpot!1234"), tok("vwr", "VwrSpot!1234")
    hdrs = {"ADMIN": ah, "MANAGER": mh, "STAFF": sh, "VIEWER": vh, "ANON": {}}

    # Give product 1 enough stock for 3 role sales
    c.put("/inventory/stock", json={"product_id": 1, "change": 5, "reason": "rbac setup"}, headers=ah)

    counter = {"n": 0}
    def next_model():
        counter["n"] += 1
        return f"RBAC-M{counter['n']}"

    # Keep track of created product ids for PUT/DELETE tests
    created_ids = []
    def create_fn(h):
        r = c.post("/inventory", json={"category": "Mobile", "brand": "TestBrand", "model": next_model(), "price": 1000, "stock": 0}, headers=h)
        if r.status_code == 201:
            created_ids.append(r.json()["id"])
        return r

    target_id = c.post("/inventory", json={"category": "Mobile", "brand": "UpdBrand", "model": "UpdM1", "price": 1000, "stock": 0}, headers=ah).json()["id"]

    matrix = [
        ("POST /inventory", create_fn, {"ADMIN": 201, "MANAGER": 201, "STAFF": 403, "VIEWER": 403, "ANON": 401}),
        ("PUT /inventory/{id}", lambda h: c.put(f"/inventory/{target_id}", json={"price": 1500}, headers=h), {"ADMIN": 200, "MANAGER": 200, "STAFF": 403, "VIEWER": 403, "ANON": 401}),
        ("DELETE /inventory/{id}", lambda h: c.delete(f"/inventory/{created_ids.pop() if created_ids and h in (ah, mh) else target_id}", headers=h), {"ADMIN": 200, "MANAGER": 200, "STAFF": 403, "VIEWER": 403, "ANON": 401}),
        ("PUT /inventory/stock", lambda h: c.put("/inventory/stock", json={"product_id": 1, "change": 1, "reason": "t"}, headers=h), {"ADMIN": 200, "MANAGER": 200, "STAFF": 200, "VIEWER": 403, "ANON": 401}),
        ("POST /inventory/sale", lambda h: c.post("/inventory/sale", json={"product_id": 1, "quantity": 1, "sale_price": 445000, "payment_method": "cash"}, headers=h), {"ADMIN": 201, "MANAGER": 201, "STAFF": 201, "VIEWER": 403, "ANON": 401}),
        ("GET /imei/history", lambda h: c.get("/imei/history", headers=h), {"ADMIN": 200, "MANAGER": 200, "STAFF": 403, "VIEWER": 403, "ANON": 401}),
        ("POST /auth/register", lambda h: c.post("/auth/register", json={"username": f"u_{id(h)}", "full_name": "Test User", "password": "Password!9", "role": "VIEWER"}, headers=h), {"ADMIN": 201, "MANAGER": 403, "STAFF": 403, "VIEWER": 403, "ANON": 401}),
        ("GET /admin/audit-logs", lambda h: c.get("/admin/audit-logs", headers=h), {"ADMIN": 200, "MANAGER": 403, "STAFF": 403, "VIEWER": 403, "ANON": 401}),
        ("GET /admin/dealers", lambda h: c.get("/admin/dealers", headers=h), {"ADMIN": 200, "MANAGER": 200, "STAFF": 403, "VIEWER": 403, "ANON": 401}),
        ("POST /admin/backup", lambda h: c.post("/admin/backup", headers=h), {"ADMIN": 200, "MANAGER": 403, "STAFF": 403, "VIEWER": 403, "ANON": 401}),
    ]

    all_ok = True
    for ep, fn, exp in matrix:
        actual = {role: fn(h).status_code for role, h in hdrs.items()}
        ok = actual == exp
        if not ok:
            all_ok = False
        print(f"[{'PASS' if ok else 'FAIL'}] {ep}: {actual}")

    # Login rate limit (4th bad login -> 429)
    codes = [c.post("/auth/login", json={"username": "rl_probe", "password": "wrong"}).status_code for _ in range(4)]
    rl_ok = codes[-1] == 429
    print(f"[{'PASS' if rl_ok else 'FAIL'}] Login rate limit (max=3): {codes}")

    # IMEI masking
    adm_imei = c.get("/imei/history", headers=ah).json()["records"][0]["imei_number"]
    mgr_imei = c.get("/imei/history", headers=mh).json()["records"][0]["imei_number"]
    mask_ok = ("*" not in adm_imei) and ("*" in mgr_imei)
    print(f"[{'PASS' if mask_ok else 'FAIL'}] IMEI masking: ADMIN={adm_imei} MANAGER={mgr_imei}")

    engine.dispose()
    shutil.rmtree(TMP, ignore_errors=True)
    sys.exit(0 if (all_ok and rl_ok and mask_ok) else 1)


if __name__ == "__main__":
    main()
