
"""Tests for application notification webhook retry behaviour."""

from unittest.mock import Mock
from urllib.error import HTTPError, URLError

from app import models
from app.routes import applications as applications_route


class SuccessfulResponse:
    """Minimal mock response compatible with urllib.request.urlopen."""

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def getcode(self):
        return 200


def create_notification_case(session_factory):
    """Create committed application records for notification tests."""

    db = session_factory()

    lead = models.Lead(
        parent_name="Retry Test Guardian",
        student_name="Retry Test Student",
        email="retry.test@example.com",
        student_grade="Grade 12",
        research_interest="Data Science",
        source="pytest",
    )

    db.add(lead)
    db.flush()

    student = models.Student(
        lead_id=lead.id,
        student_name=lead.student_name,
        grade=lead.student_grade,
        school="Demo School",
        timezone="Asia/Kolkata",
    )

    db.add(student)
    db.flush()

    application = models.Application(
        student_id=student.id,
        research_interest="Data Science",
        status="submitted",
    )

    db.add(application)
    db.commit()
    db.refresh(application)

    return db, application, lead, student


def get_notification_audit(db, application_id):
    return (
        db.query(models.AuditLog)
        .filter(
            models.AuditLog.entity_type == "application",
            models.AuditLog.entity_id == application_id,
            models.AuditLog.action.in_([
                "application_notification_webhook_accepted",
                "application_notification_webhook_failed",
            ]),
        )
        .one()
    )


def test_notification_retries_temporary_http_failure_then_succeeds(
    api, monkeypatch
):
    """A temporary HTTP 503 should be retried and eventually succeed."""

    _, session_factory = api
    db, application, lead, student = create_notification_case(
        session_factory
    )

    try:
        monkeypatch.setattr(
            applications_route,
            "APPLICATION_NOTIFICATION_WEBHOOK_URL",
            "https://n8n.example.com/webhook/test",
        )

        temporary_error = HTTPError(
            url="https://n8n.example.com/webhook/test",
            code=503,
            msg="Service Unavailable",
            hdrs=None,
            fp=None,
        )

        urlopen_mock = Mock(
            side_effect=[
                temporary_error,
                SuccessfulResponse(),
            ]
        )

        sleep_calls = []

        monkeypatch.setattr(
            applications_route,
            "urlopen",
            urlopen_mock,
        )
        monkeypatch.setattr(
            applications_route.time,
            "sleep",
            sleep_calls.append,
        )

        applications_route._trigger_application_notification(
            application,
            lead,
            student,
            db,
        )

        audit = get_notification_audit(db, application.id)

        assert urlopen_mock.call_count == 2
        assert sleep_calls == [1]
        assert audit.action == "application_notification_webhook_accepted"
        assert "after 2 attempt(s)" in audit.notes

    finally:
        db.close()


def test_notification_stops_after_three_temporary_network_failures(
    api, monkeypatch
):
    """Three network failures should produce a failed audit entry."""

    _, session_factory = api
    db, application, lead, student = create_notification_case(
        session_factory
    )

    try:
        monkeypatch.setattr(
            applications_route,
            "APPLICATION_NOTIFICATION_WEBHOOK_URL",
            "https://n8n.example.com/webhook/test",
        )

        def always_fail(*args, **kwargs):
            raise URLError("Temporary network failure")

        urlopen_mock = Mock(side_effect=always_fail)
        sleep_calls = []

        monkeypatch.setattr(
            applications_route,
            "urlopen",
            urlopen_mock,
        )
        monkeypatch.setattr(
            applications_route.time,
            "sleep",
            sleep_calls.append,
        )

        applications_route._trigger_application_notification(
            application,
            lead,
            student,
            db,
        )

        audit = get_notification_audit(db, application.id)

        # Three attempts were made, with 1s and 2s delays.
        assert urlopen_mock.call_count == 3
        assert sleep_calls == [1, 2]

        assert audit.action == "application_notification_webhook_failed"
        assert audit.new_value == "failed"
        assert "after 3 attempt(s)" in audit.notes

        # A failed notification must not delete the saved application.
        saved_application = (
            db.query(models.Application)
            .filter(models.Application.id == application.id)
            .one_or_none()
        )

        assert saved_application is not None
        assert saved_application.status == "submitted"

    finally:
        db.close()


def test_permanent_http_400_failure_is_not_retried(
    api, monkeypatch
):
    """A permanent HTTP 400 error should stop after one attempt."""

    _, session_factory = api
    db, application, lead, student = create_notification_case(
        session_factory
    )

    try:
        monkeypatch.setattr(
            applications_route,
            "APPLICATION_NOTIFICATION_WEBHOOK_URL",
            "https://n8n.example.com/webhook/test",
        )

        permanent_error = HTTPError(
            url="https://n8n.example.com/webhook/test",
            code=400,
            msg="Bad Request",
            hdrs=None,
            fp=None,
        )

        urlopen_mock = Mock(side_effect=permanent_error)
        sleep_calls = []

        monkeypatch.setattr(
            applications_route,
            "urlopen",
            urlopen_mock,
        )
        monkeypatch.setattr(
            applications_route.time,
            "sleep",
            sleep_calls.append,
        )

        applications_route._trigger_application_notification(
            application,
            lead,
            student,
            db,
        )

        audit = get_notification_audit(db, application.id)

        assert urlopen_mock.call_count == 1
        assert sleep_calls == []
        assert audit.action == "application_notification_webhook_failed"
        assert "after 1 attempt(s)" in audit.notes

    finally:
        db.close()
