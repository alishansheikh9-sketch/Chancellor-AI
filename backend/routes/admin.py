"""
backend/routes/admin.py
Admin-only Operational Endpoints (Phase 12):
  GET  /admin/audit-logs -> security & inventory audit trail (ADMIN only)
  POST /admin/backup     -> create & verify timestamped SQLite backup (ADMIN only)
  GET  /admin/dealers    -> dealer ledger readiness overview (ADMIN/MANAGER)
"""

import datetime
import os
import shutil
import sqlite3

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.database import DATABASE_URL, get_db
from backend.models import AuditLog, Dealer, DealerPayment, DealerPurchase, User
from backend.security import require_roles, write_audit_log

router = APIRouter(prefix="/admin", tags=["Admin & Ledger"])

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
BACKUP_DIR = os.path.join(ROOT_DIR, "backups")


@router.get("/audit-logs", summary="View security & operation audit logs (ADMIN only)")
def audit_logs(
    limit: int = 100,
    _admin: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    rows = db.query(AuditLog).order_by(AuditLog.id.desc()).limit(min(limit, 500)).all()
    return {
        "total": len(rows),
        "logs": [
            {
                "id": r.id,
                "actor": r.actor_username,
                "action": r.action,
                "entity_type": r.entity_type,
                "entity_id": r.entity_id,
                "details": r.details,
                "created_at": r.created_at,
            }
            for r in rows
        ],
    }


@router.post("/backup", summary="Create verified timestamped SQLite backup (ADMIN only)")
def backup_database(
    admin: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    if not DATABASE_URL.startswith("sqlite:///"):
        raise HTTPException(status_code=400, detail="Automated file backup endpoint supports SQLite only.")

    os.makedirs(BACKUP_DIR, exist_ok=True)
    db_path = DATABASE_URL.replace("sqlite:///", "")
    if not os.path.isabs(db_path):
        db_path = os.path.abspath(os.path.join(ROOT_DIR, db_path))
    if not os.path.exists(db_path):
        raise HTTPException(status_code=404, detail="Database file not found.")

    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    bak_name = f"chancellor_backup_{ts}.db"
    bak_path = os.path.join(BACKUP_DIR, bak_name)

    shutil.copy2(db_path, bak_path)

    con = sqlite3.connect(bak_path)
    try:
        integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
    finally:
        con.close()

    if integrity != "ok":
        raise HTTPException(status_code=500, detail="Backup integrity check failed.")

    write_audit_log(db, admin, "DB_BACKUP_CREATED", "database", bak_name, f"integrity={integrity}")
    db.commit()
    return {"status": "ok", "backup_file": bak_name, "integrity": integrity}


@router.get("/dealers", summary="Dealer ledger readiness overview (ADMIN/MANAGER)")
def dealers_overview(
    _user: User = Depends(require_roles("ADMIN", "MANAGER")),
    db: Session = Depends(get_db),
):
    dealers = db.query(Dealer).order_by(Dealer.id).all()
    summary = []
    for d in dealers:
        total_purchases = sum(p.total_cost for p in db.query(DealerPurchase).filter(DealerPurchase.dealer_id == d.id).all())
        total_payments = sum(p.amount for p in db.query(DealerPayment).filter(DealerPayment.dealer_id == d.id).all())
        summary.append({
            "id": d.id,
            "name": d.name,
            "contact": d.contact,
            "market_area": d.market_area,
            "total_purchases_pkr": round(total_purchases, 2),
            "total_payments_pkr": round(total_payments, 2),
            "outstanding_balance_pkr": round(total_purchases - total_payments, 2),
        })
    return {"total_dealers": len(summary), "dealers": summary}
