"""Regression tests for administrator workflow monitoring."""

from datetime import datetime

from app import models


def test_monitoring_overview_returns_notification_summary_and_attempts(api):
    client, session_factory = api
    db = session_factory()
    try:
        db.add_all([
            models.AuditLog(
                entity_type="application",
                entity_id=71,
                action="application_notification_webhook_accepted",
                actor="system:n8n_integration",
                notes="n8n accepted the request after 2 attempt(s).",
                created_at=datetime.utcnow(),
            ),
            models.AuditLog(
                entity_type="application",
                entity_id=72,
                action="application_notification_webhook_failed",
                actor="system:n8n_integration",
                notes="Application saved, but notification failed after 3 attempt(s).",
                created_at=datetime.utcnow(),
            ),
        ])
        db.commit()
    finally:
        db.close()

    response = client.get("/api/monitoring/overview")
    assert response.status_code == 200
    body = response.json()
    assert body["summary"]["notification_success"] == 1
    assert body["summary"]["notification_failed"] == 1

    notification_events = [
        event for event in body["events"] if event["source"] == "notification"
    ]
    assert len(notification_events) == 2
    assert {event["attempts"] for event in notification_events} == {2, 3}
    assert {event["status"] for event in notification_events} == {"success", "failed"}


def test_monitoring_endpoint_rejects_unauthenticated_request(api):
    client, _ = api
    saved_authorization = client.headers.pop("Authorization", None)
    try:
        response = client.get("/api/monitoring/overview")
    finally:
        if saved_authorization:
            client.headers["Authorization"] = saved_authorization
    assert response.status_code == 401
