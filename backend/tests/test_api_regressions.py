"""Regression tests for critical RISE admissions and payment workflows."""
from __future__ import annotations

from app import models


def seed_payment_case(session_factory):
    db = session_factory()
    try:
        lead = models.Lead(
            parent_name="Demo Guardian",
            student_name="Payment Regression Student",
            email="payment.regression@example.com",
            phone="+919876500001",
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
            status="shortlisted",
        )
        mentor = models.Mentor(
            name="Dr. Pytest Mentor",
            email="pytest.mentor@example.com",
            expertise="Data Science and Statistics",
            timezone="Asia/Kolkata",
            max_students=2,
            is_available=True,
            is_active=True,
            subject_areas=["data_science"],
            subfields=["data_analytics"],
            methodology_expertise=["quantitative"],
            supported_readiness_levels=["beginner", "intermediate"],
            available_utc_slots=["sat_08_12_utc"],
            mentoring_styles=["structured_guidance"],
        )
        db.add_all([application, mentor])
        db.flush()

        assignment = models.Assignment(
            application_id=application.id,
            mentor_id=mentor.id,
            status="confirmed",
        )
        db.add(assignment)
        db.flush()

        enrollment = models.Enrollment(
            assignment_id=assignment.id,
            application_id=application.id,
            student_id=student.id,
            status="payment_pending",
        )
        db.add(enrollment)
        db.flush()

        payment = models.Payment(
            enrollment_id=enrollment.id,
            provider="mock_gateway",
            provider_payment_id="mock_pay_pytest_regression_001",
            amount_paise=100000,
            currency="INR",
            status="pending",
        )
        db.add(payment)
        db.commit()
        return payment.provider_payment_id
    finally:
        db.close()


def test_duplicate_enquiry_is_rejected(api):
    client, _ = api
    payload = {
        "parent_name": "Demo Guardian",
        "student_name": "Duplicate Test Student",
        "email": "duplicate.enquiry@example.com",
        "phone": "+919876500002",
        "student_grade": "Grade 11",
        "research_interest": "Artificial Intelligence",
        "source": "pytest",
    }

    first = client.post("/api/leads/", json=payload)
    second = client.post("/api/leads/", json=payload)

    assert first.status_code == 201
    assert second.status_code == 409
    assert second.json()["detail"] == "This enquiry already exists."


def test_invalid_application_status_transition_is_rejected(api):
    client, session_factory = api
    db = session_factory()
    try:
        lead = models.Lead(
            parent_name="Demo Guardian",
            student_name="Status Test Student",
            email="status.test@example.com",
            student_grade="Grade 12",
            source="pytest",
        )
        db.add(lead)
        db.flush()
        student = models.Student(
            lead_id=lead.id,
            student_name=lead.student_name,
            grade=lead.student_grade,
            timezone="Asia/Kolkata",
        )
        db.add(student)
        db.flush()
        application = models.Application(
            student_id=student.id,
            research_interest="Computer Science",
            status="submitted",
        )
        db.add(application)
        db.commit()
        application_id = application.id
    finally:
        db.close()

    response = client.patch(
        f"/api/applications/{application_id}/status",
        json={
            "status": "shortlisted",
            "notes": "This direct transition must be rejected.",
        },
    )

    assert response.status_code == 409
    assert "Invalid status transition" in response.json()["detail"]


def test_payment_webhook_is_idempotent_and_activates_enrollment(api):
    client, session_factory = api
    provider_payment_id = seed_payment_case(session_factory)
    payload = {
        "provider_event_id": "evt_pytest_duplicate_001",
        "provider_payment_id": provider_payment_id,
        "event_type": "payment.succeeded",
        "amount_paise": 100000,
        "currency": "INR",
        "payload": {"source": "pytest"},
    }

    first = client.post("/api/payments/webhook/mock", json=payload)
    second = client.post("/api/payments/webhook/mock", json=payload)

    assert first.status_code == 200
    assert first.json()["duplicate"] is False
    assert first.json()["payment_status"] == "paid"
    assert first.json()["enrollment_status"] == "active"
    assert first.json()["onboarding_tasks_created"] == 5

    assert second.status_code == 200
    assert second.json()["duplicate"] is True
    assert second.json()["payment_status"] == "paid"


def test_payment_amount_mismatch_is_rejected_without_activation(api):
    client, session_factory = api
    provider_payment_id = seed_payment_case(session_factory)
    payload = {
        "provider_event_id": "evt_pytest_amount_mismatch_001",
        "provider_payment_id": provider_payment_id,
        "event_type": "payment.succeeded",
        "amount_paise": 99999,
        "currency": "INR",
        "payload": {"source": "pytest"},
    }

    response = client.post("/api/payments/webhook/mock", json=payload)

    assert response.status_code == 409
    assert "amount does not match" in response.json()["detail"]

    db = session_factory()
    try:
        payment = db.query(models.Payment).filter_by(
            provider_payment_id=provider_payment_id
        ).one()
        enrollment = db.query(models.Enrollment).filter_by(
            id=payment.enrollment_id
        ).one()
        assert payment.status == "pending"
        assert enrollment.status == "payment_pending"
    finally:
        db.close()


def test_existing_pending_payment_is_reused(api):
    client, session_factory = api
    provider_payment_id = seed_payment_case(session_factory)
    db = session_factory()
    try:
        enrollment_id = db.query(models.Payment).filter_by(
            provider_payment_id=provider_payment_id
        ).one().enrollment_id
    finally:
        db.close()

    first = client.post("/api/payments/", json={"enrollment_id": enrollment_id})
    second = client.post("/api/payments/", json={"enrollment_id": enrollment_id})

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["id"] == second.json()["id"]
    assert first.json()["provider_payment_id"] == second.json()["provider_payment_id"]
