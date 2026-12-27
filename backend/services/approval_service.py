"""
backend/services/approval_service.py
Human-in-the-Loop Approval Service for Phase 15 LangGraph Agentic AI:
  - Validates proposed sensitive actions & arguments server-side before creating pending approvals.
  - Enforces strict role permissions on both requesting and approving users.
  - Enforces expiration, duplicate/replay protection, and atomic transaction execution.
  - Executes approved actions ONLY from server-stored validated_args_json (never client-supplied args).
"""

import json
import uuid
from datetime import datetime, timedelta
from typing import Any, Dict, Optional

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy.orm import Session

from backend.models import AgentApproval, Product, User
from backend.schemas import (
    ExchangeRequest,
    IMEIRegisterRequest,
    SaleRequest,
    StockUpdateRequest,
)
from backend.security import mask_imei, validate_imei_format, write_audit_log
from backend.routes.inventory import (
    delete_product as route_archive_product,
    record_sale as route_record_sale,
    update_stock as route_update_stock,
)
from backend.routes.imei import register_imei as route_register_imei
from backend.routes.sales import create_exchange as route_create_exchange

APPROVAL_TTL_MINUTES = 30

ACTION_POLICIES: Dict[str, Dict[str, set[str]]] = {
    "record_sale": {
        "request_roles": {"ADMIN", "MANAGER", "STAFF"},
        "approve_roles": {"ADMIN", "MANAGER"},
    },
    "update_stock": {
        "request_roles": {"ADMIN", "MANAGER", "STAFF"},
        "approve_roles": {"ADMIN", "MANAGER"},
    },
    "register_imei": {
        "request_roles": {"ADMIN", "MANAGER", "STAFF"},
        "approve_roles": {"ADMIN", "MANAGER"},
    },
    "create_exchange": {
        "request_roles": {"ADMIN", "MANAGER", "STAFF"},
        "approve_roles": {"ADMIN", "MANAGER"},
    },
    "archive_product": {
        "request_roles": {"ADMIN", "MANAGER"},
        "approve_roles": {"ADMIN", "MANAGER"},
    },
}


def can_request_action(role: str, action: str) -> bool:
    policy = ACTION_POLICIES.get(action)
    return bool(policy and role in policy["request_roles"])


def can_approve_action(role: str, action: str) -> bool:
    policy = ACTION_POLICIES.get(action)
    return bool(policy and role in policy["approve_roles"])


def _validate_action_args(action: str, raw_args: Dict[str, Any], db: Session) -> tuple[Dict[str, Any], str]:
    """Validate and normalize action arguments server-side; return (validated_dict, safe_summary)."""
    if action not in ACTION_POLICIES:
        raise HTTPException(status_code=400, detail=f"Unsupported sensitive action '{action}'.")

    try:
        if action == "record_sale":
            args = dict(raw_args)
            if not args.get("idempotency_key"):
                args["idempotency_key"] = f"agent-sale-{uuid.uuid4().hex[:12]}"
            model = SaleRequest(**args)
            p = db.query(Product).filter(Product.id == model.product_id, Product.is_archived == False).first()
            if not p:
                raise HTTPException(status_code=404, detail=f"Product ID {model.product_id} not found.")
            if p.stock < model.quantity:
                raise HTTPException(status_code=400, detail=f"Insufficient stock for {p.brand} {p.model} (available: {p.stock}).")
            imei_note = f", IMEI: {mask_imei(validate_imei_format(model.imei_number))}" if model.imei_number else ""
            summary = (
                f"Record sale of {model.quantity}x {p.brand} {p.model} at Rs. {model.sale_price:,.0f} "
                f"({model.payment_method}{imei_note})"
            )
            return model.model_dump(), summary

        if action == "update_stock":
            args = dict(raw_args)
            if "change_amount" in args and "change" not in args:
                args["change"] = args.pop("change_amount")
            model = StockUpdateRequest(**args)
            p = db.query(Product).filter(Product.id == model.product_id, Product.is_archived == False).first()
            if not p:
                raise HTTPException(status_code=404, detail=f"Product ID {model.product_id} not found.")
            new_stock = p.stock + model.change
            if new_stock < 0:
                raise HTTPException(status_code=400, detail=f"Stock cannot become negative ({p.stock} + {model.change} = {new_stock}).")
            summary = (
                f"Adjust stock for {p.brand} {p.model} (ID {p.id}): {p.stock} -> {new_stock} "
                f"({model.change:+d}, reason: {model.reason})"
            )
            return model.model_dump(), summary

        if action == "register_imei":
            model = IMEIRegisterRequest(**raw_args)
            cleaned = validate_imei_format(model.imei_number)
            p = db.query(Product).filter(Product.id == model.product_id, Product.is_archived == False).first()
            if not p:
                raise HTTPException(status_code=404, detail=f"Product ID {model.product_id} not found.")
            summary = f"Register IMEI {mask_imei(cleaned)} for {p.brand} {p.model} (ID {p.id})"
            data = model.model_dump()
            data["imei_number"] = cleaned
            return data, summary

        if action == "create_exchange":
            model = ExchangeRequest(**raw_args)
            old_p = db.query(Product).filter(Product.id == model.old_product_id).first()
            new_p = db.query(Product).filter(Product.id == model.new_product_id, Product.is_archived == False).first()
            if not old_p or not new_p:
                raise HTTPException(status_code=404, detail="Old or new product not found for exchange.")
            if new_p.stock < 1:
                raise HTTPException(status_code=400, detail=f"New product {new_p.brand} {new_p.model} is out of stock.")
            diff = model.new_sale_price - model.old_trade_value
            summary = (
                f"Exchange {old_p.brand} {old_p.model} (trade-in Rs. {model.old_trade_value:,.0f}) "
                f"for {new_p.brand} {new_p.model} (Rs. {model.new_sale_price:,.0f}, diff Rs. {diff:,.0f})"
            )
            return model.model_dump(), summary

        if action == "archive_product":
            pid = int(raw_args.get("product_id"))
            p = db.query(Product).filter(Product.id == pid, Product.is_archived == False).first()
            if not p:
                raise HTTPException(status_code=404, detail=f"Active product ID {pid} not found.")
            summary = f"Archive/delete product #{pid}: {p.brand} {p.model} ({p.variant})"
            return {"product_id": pid}, summary

    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.errors()) from exc
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    raise HTTPException(status_code=400, detail=f"Unsupported action '{action}'.")


def create_pending_approval(
    *,
    user: User,
    proposed_action: str,
    raw_args: Dict[str, Any],
    db: Session,
    execution_id: Optional[str] = None,
    ttl_minutes: int = APPROVAL_TTL_MINUTES,
) -> AgentApproval:
    if not can_request_action(user.role, proposed_action):
        raise HTTPException(
            status_code=403,
            detail=f"Role '{user.role}' is not permitted to request '{proposed_action}'.",
        )

    validated_args, summary = _validate_action_args(proposed_action, raw_args, db)
    now = datetime.utcnow()
    approval = AgentApproval(
        approval_id=f"apr-{uuid.uuid4().hex[:12]}",
        execution_id=execution_id,
        requesting_user_id=user.id,
        requesting_username=user.username,
        requesting_role=user.role,
        proposed_action=proposed_action,
        validated_args_json=json.dumps(validated_args),
        summary=summary,
        status="pending",
        created_at=now,
        expires_at=now + timedelta(minutes=ttl_minutes),
    )
    db.add(approval)
    write_audit_log(
        db,
        user,
        action="AGENT_APPROVAL_CREATED",
        entity_type="agent_approval",
        entity_id=approval.approval_id,
        details=f"proposed={proposed_action} summary={summary}",
    )
    db.commit()
    db.refresh(approval)
    return approval


def serialize_approval(a: AgentApproval, viewer_role: str) -> Dict[str, Any]:
    """Serialize approval safely, masking any IMEI fields for non-ADMIN viewers."""
    args = json.loads(a.validated_args_json or "{}")
    if viewer_role != "ADMIN":
        for key in ("imei_number", "old_imei", "new_imei"):
            if args.get(key):
                args[key] = mask_imei(str(args[key]))
    return {
        "approval_id": a.approval_id,
        "execution_id": a.execution_id,
        "requesting_username": a.requesting_username,
        "requesting_role": a.requesting_role,
        "proposed_action": a.proposed_action,
        "validated_args": args,
        "summary": a.summary,
        "status": a.status,
        "approving_username": a.approving_username,
        "decision_note": a.decision_note,
        "execution_result": json.loads(a.execution_result_json) if a.execution_result_json else None,
        "created_at": a.created_at.isoformat() if a.created_at else None,
        "expires_at": a.expires_at.isoformat() if a.expires_at else None,
        "decided_at": a.decided_at.isoformat() if a.decided_at else None,
    }


def approve_and_execute(
    *,
    approval_id: str,
    approver: User,
    decision_note: Optional[str],
    db: Session,
) -> AgentApproval:
    approval = db.query(AgentApproval).filter(AgentApproval.approval_id == approval_id).first()
    if not approval:
        raise HTTPException(status_code=404, detail=f"Approval '{approval_id}' not found.")

    if not can_approve_action(approver.role, approval.proposed_action):
        raise HTTPException(
            status_code=403,
            detail=f"Role '{approver.role}' is not authorized to approve '{approval.proposed_action}'.",
        )

    if approval.status != "pending":
        raise HTTPException(
            status_code=409,
            detail=f"Approval '{approval_id}' is already '{approval.status}' and cannot be replayed.",
        )

    now = datetime.utcnow()
    if approval.expires_at and now > approval.expires_at:
        approval.status = "expired"
        approval.decided_at = now
        approval.decision_note = decision_note or "Expired before approval."
        db.commit()
        raise HTTPException(status_code=410, detail=f"Approval '{approval_id}' has expired.")

    # Execute ONLY the server-stored validated_args_json
    args = json.loads(approval.validated_args_json)
    try:
        if approval.proposed_action == "record_sale":
            res = route_record_sale(SaleRequest(**args), user=approver, db=db)
            result_dict = res.model_dump() if hasattr(res, "model_dump") else dict(res)
        elif approval.proposed_action == "update_stock":
            result_dict = route_update_stock(StockUpdateRequest(**args), user=approver, db=db)
        elif approval.proposed_action == "register_imei":
            res = route_register_imei(IMEIRegisterRequest(**args), user=approver, db=db)
            result_dict = res.model_dump() if hasattr(res, "model_dump") else dict(res)
        elif approval.proposed_action == "create_exchange":
            res = route_create_exchange(ExchangeRequest(**args), user=approver, db=db)
            result_dict = res.model_dump() if hasattr(res, "model_dump") else dict(res)
        elif approval.proposed_action == "archive_product":
            result_dict = route_archive_product(int(args["product_id"]), user=approver, db=db)
        else:
            raise HTTPException(status_code=400, detail=f"Unsupported action '{approval.proposed_action}'.")

        approval.status = "approved_executed"
        approval.approving_user_id = approver.id
        approval.approving_username = approver.username
        approval.decision_note = decision_note
        approval.execution_result_json = json.dumps(result_dict, default=str)
        approval.decided_at = datetime.utcnow()
        write_audit_log(
            db,
            approver,
            action="AGENT_APPROVAL_EXECUTED",
            entity_type="agent_approval",
            entity_id=approval.approval_id,
            details=f"executed={approval.proposed_action}",
        )
        db.commit()
        db.refresh(approval)
        return approval

    except HTTPException as exc:
        db.rollback()
        approval = db.query(AgentApproval).filter(AgentApproval.approval_id == approval_id).first()
        approval.status = "failed"
        approval.approving_user_id = approver.id
        approval.approving_username = approver.username
        approval.decision_note = decision_note
        approval.execution_result_json = json.dumps({"error": exc.detail})
        approval.decided_at = datetime.utcnow()
        db.commit()
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    except Exception as exc:
        db.rollback()
        approval = db.query(AgentApproval).filter(AgentApproval.approval_id == approval_id).first()
        approval.status = "failed"
        approval.approving_user_id = approver.id
        approval.approving_username = approver.username
        approval.decision_note = decision_note
        approval.execution_result_json = json.dumps({"error": str(exc)})
        approval.decided_at = datetime.utcnow()
        db.commit()
        raise HTTPException(status_code=500, detail=f"Approved action execution failed: {exc}") from exc


def reject_approval(
    *,
    approval_id: str,
    approver: User,
    decision_note: Optional[str],
    db: Session,
) -> AgentApproval:
    approval = db.query(AgentApproval).filter(AgentApproval.approval_id == approval_id).first()
    if not approval:
        raise HTTPException(status_code=404, detail=f"Approval '{approval_id}' not found.")

    if not can_approve_action(approver.role, approval.proposed_action):
        raise HTTPException(
            status_code=403,
            detail=f"Role '{approver.role}' is not authorized to reject '{approval.proposed_action}'.",
        )

    if approval.status != "pending":
        raise HTTPException(
            status_code=409,
            detail=f"Approval '{approval_id}' is already '{approval.status}'.",
        )

    approval.status = "rejected"
    approval.approving_user_id = approver.id
    approval.approving_username = approver.username
    approval.decision_note = decision_note or "Rejected by reviewer."
    approval.decided_at = datetime.utcnow()
    write_audit_log(
        db,
        approver,
        action="AGENT_APPROVAL_REJECTED",
        entity_type="agent_approval",
        entity_id=approval.approval_id,
        details=f"rejected={approval.proposed_action}",
    )
    db.commit()
    db.refresh(approval)
    return approval
