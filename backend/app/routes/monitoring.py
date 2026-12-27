"""Administrator workflow monitoring endpoints."""

import re
from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app import models
from app.database import get_db


router = APIRouter(
    prefix="/api/monitoring",
    tags=["Workflow Monitoring"],
)

_ATTEMPTS_PATTERN = re.compile(r"after\s+(\d+)\s+attempt", re.IGNORECASE)


def _notification_status(action: str) -> str:
    if action.endswith("_accepted"):
        return "success"
    if action.endswith("_failed"):
        return "failed"
    return "recorded"


def _audit_event(row: models.AuditLog) -> dict:
    is_notification = "notification" in (row.action or "").lower()
    attempts = None
    if row.notes:
        match = _ATTEMPTS_PATTERN.search(row.notes)
        if match:
            attempts = int(match.group(1))

    return {
        "id": f"audit-{row.id}",
        "source": "notification" if is_notification else "audit_log",
        "event_type": "notification" if is_notification else "operational_audit",
        "entity_type": row.entity_type,
        "entity_id": row.entity_id,
        "action": row.action,
        "status": _notification_status(row.action) if is_notification else "recorded",
        "actor": row.actor,
        "message": row.notes or row.action,
        "occurred_at": row.created_at,
        "attempts": attempts,
        "provider_event_id": None,
        "payment_id": None,
    }


def _payment_event(row: models.PaymentWebhookEvent) -> dict:
    raw_status = (row.processing_status or "unknown").lower()
    if raw_status in {"processed", "success", "succeeded", "accepted"}:
        display_status = "success"
    elif raw_status in {"failed", "failure", "rejected", "error"}:
        display_status = "failed"
    else:
        display_status = "recorded"

    message = row.error_message or f"Payment webhook {row.event_type} was {raw_status}."

    return {
        "id": f"payment-webhook-{row.id}",
        "source": "payment_webhook",
        "event_type": "payment_webhook",
        "entity_type": "payment",
        "entity_id": row.payment_id,
        "action": row.event_type,
        "status": display_status,
        "actor": "payment_provider",
        "message": message,
        "occurred_at": row.processed_at or row.received_at,
        "attempts": None,
        "provider_event_id": row.provider_event_id,
        "payment_id": row.payment_id,
    }


@router.get("/overview")
def get_monitoring_overview(
    limit: int = Query(default=100, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """Return recent audit/payment events and aggregate workflow counts."""
    audit_query = db.query(models.AuditLog)
    payment_query = db.query(models.PaymentWebhookEvent)

    total_audit_events = audit_query.count()
    total_payment_events = payment_query.count()

    notification_success = audit_query.filter(
        models.AuditLog.action == "application_notification_webhook_accepted"
    ).count()
    notification_failed = audit_query.filter(
        models.AuditLog.action == "application_notification_webhook_failed"
    ).count()

    payment_success = payment_query.filter(
        func.lower(models.PaymentWebhookEvent.processing_status) == "processed"
    ).count()
    payment_failed = payment_query.filter(
        func.lower(models.PaymentWebhookEvent.processing_status).in_(
            ["failed", "rejected", "error"]
        )
    ).count()

    recent_audit = (
        audit_query.order_by(models.AuditLog.created_at.desc()).limit(limit).all()
    )
    recent_payments = (
        payment_query.order_by(models.PaymentWebhookEvent.received_at.desc()).limit(limit).all()
    )

    events = [_audit_event(row) for row in recent_audit]
    events.extend(_payment_event(row) for row in recent_payments)
    events.sort(key=lambda event: event["occurred_at"] or datetime.min, reverse=True)

    return {
        "summary": {
            "total_events": total_audit_events + total_payment_events,
            "successful_events": notification_success + payment_success,
            "failed_events": notification_failed + payment_failed,
            "notification_success": notification_success,
            "notification_failed": notification_failed,
            "payment_webhooks": total_payment_events,
            "payment_webhooks_failed": payment_failed,
        },
        "events": events[:limit],
        "generated_at": datetime.utcnow(),
    }
