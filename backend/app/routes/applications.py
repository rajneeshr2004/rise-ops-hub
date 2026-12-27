
import json
import logging
import os
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from app import models, schemas
from app.database import get_db


router = APIRouter(
    prefix="/api/applications",
    tags=["Applications"],
)

logger = logging.getLogger(__name__)

# Local development default. Set APPLICATION_NOTIFICATION_WEBHOOK_URL in
# the deployment environment to the public n8n production webhook URL.
APPLICATION_NOTIFICATION_WEBHOOK_URL = os.getenv(
    "APPLICATION_NOTIFICATION_WEBHOOK_URL",
    "http://127.0.0.1:5678/webhook/rise-application-submitted",
).strip()

# Notification retry configuration
NOTIFICATION_MAX_ATTEMPTS = 3
NOTIFICATION_RETRY_DELAY_SECONDS = 1
NOTIFICATION_TIMEOUT_SECONDS = 5


def _is_retryable_notification_status(status_code: int) -> bool:
    """Return whether an HTTP status should trigger another attempt."""
    return (
        status_code in {408, 429}
        or 500 <= status_code <= 599
    )


# ==========================================
# ALLOWED APPLICATION STATUS TRANSITIONS
# ==========================================

ALLOWED_TRANSITIONS = {
    "submitted": {"under_review"},
    "under_review": {"shortlisted", "rejected", "information_required"},
    "information_required": {"under_review"},
    "shortlisted": set(),
    "rejected": set(),
}


# ==========================================
# APPLICATION NOTIFICATION WITH RETRIES
# ==========================================

def _trigger_application_notification(
    application, lead, student, db: Session
) -> None:
    """
    Notify n8n after an application has been committed.

    Temporary network and server errors are retried.
    Permanent HTTP errors are not retried.

    The application remains saved even if notification delivery fails.
    The final notification result is recorded in the audit log.
    """

    payload = {
        "application_reference": f"APP-{application.id:04d}",
        "application_id": application.id,
        "student_name": student.student_name,
        "parent_email": lead.email,
        "lead_id": lead.id,
        "research_interest": application.research_interest,
        "subject_area": application.subject_area,
        "subfield": application.subfield,
        "proposed_topic": application.proposed_topic,
        "readiness_level": application.readiness_level,
        "status": application.status,
        "school": student.school,
        "timezone": student.timezone,
    }

    delivered = False
    attempts_made = 0
    failure_detail = "Unknown notification failure."

    for attempt in range(1, NOTIFICATION_MAX_ATTEMPTS + 1):
        attempts_made = attempt
        retryable = False

        try:
            if not APPLICATION_NOTIFICATION_WEBHOOK_URL:
                raise RuntimeError(
                    "APPLICATION_NOTIFICATION_WEBHOOK_URL is not configured."
                )

            request = Request(
                APPLICATION_NOTIFICATION_WEBHOOK_URL,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )

            with urlopen(
                request,
                timeout=NOTIFICATION_TIMEOUT_SECONDS,
            ) as response:
                response_status = response.getcode()

            if 200 <= response_status < 300:
                delivered = True
                break

            failure_detail = (
                f"n8n returned HTTP status {response_status}."
            )

            retryable = _is_retryable_notification_status(
                response_status
            )

        except HTTPError as exc:
            failure_detail = (
                f"HTTP {exc.code}: {str(exc.reason)[:200]}"
            )

            retryable = _is_retryable_notification_status(exc.code)

        except (URLError, TimeoutError, OSError) as exc:
            failure_detail = (
                f"{type(exc).__name__}: {str(exc)[:200]}"
            )

            retryable = True

        except Exception as exc:
            failure_detail = (
                f"{type(exc).__name__}: {str(exc)[:200]}"
            )

            logger.exception(
                "Unexpected notification error for application %s",
                application.id,
            )

            retryable = False

        # Stop when the error is permanent or all attempts are exhausted.
        if not retryable or attempt == NOTIFICATION_MAX_ATTEMPTS:
            break

        # Progressive delay: 1 second, then 2 seconds.
        retry_delay = NOTIFICATION_RETRY_DELAY_SECONDS * attempt

        logger.warning(
            "Application notification attempt %s/%s failed for "
            "application %s. Retrying in %s second(s). Error: %s",
            attempt,
            NOTIFICATION_MAX_ATTEMPTS,
            application.id,
            retry_delay,
            failure_detail,
        )

        time.sleep(retry_delay)

    # Record the final outcome.
    if delivered:
        action = "application_notification_webhook_accepted"

        note = (
            "n8n accepted the application-submission notification "
            f"request after {attempts_made} attempt(s)."
        )

        logger.info(note)

    else:
        action = "application_notification_webhook_failed"

        note = (
            "Application saved, but n8n notification failed after "
            f"{attempts_made} attempt(s): {failure_detail}"
        )

        logger.warning(note)

    # Persist notification outcome in the existing audit table.
    try:
        db.add(
            models.AuditLog(
                entity_type="application",
                entity_id=application.id,
                action=action,
                old_value=None,
                new_value="accepted" if delivered else "failed",
                actor="system:n8n_integration",
                notes=note,
            )
        )

        db.commit()

    except SQLAlchemyError:
        db.rollback()

        logger.exception(
            "Unable to record the n8n notification result "
            "for application %s",
            application.id,
        )


# ==========================================
# POST: PUBLIC STUDENT RESEARCH APPLICATION
# ==========================================

@router.post(
    "/public",
    response_model=schemas.ApplicationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_public_application(
    application_data: schemas.PublicApplicationCreate,
    db: Session = Depends(get_db),
):
    """
    Submit an application against an existing lead.

    The lead ID and guardian email must match. This is lightweight demo
    verification, not OTP authentication.
    """

    lead = db.query(models.Lead).filter(
        models.Lead.id == application_data.lead_id
    ).first()

    supplied_email = str(application_data.parent_email).strip().casefold()
    stored_email = str(lead.email).strip().casefold() if lead else ""

    if not lead or supplied_email != stored_email:
        raise HTTPException(
            status_code=404,
            detail="The application link or guardian email could not be verified.",
        )

    research_interest = application_data.research_interest.strip()

    if not research_interest:
        raise HTTPException(
            status_code=422,
            detail="Research interest cannot be empty.",
        )

    try:
        student = db.query(models.Student).filter(
            models.Student.lead_id == lead.id
        ).first()

        if not student:
            student = models.Student(
                lead_id=lead.id,
                student_name=lead.student_name,
                grade=lead.student_grade,
                school=application_data.school,
                timezone=application_data.timezone,
            )

            db.add(student)
            db.flush()

        else:
            if application_data.school is not None:
                student.school = application_data.school

            student.timezone = application_data.timezone

        existing_application = db.query(models.Application).filter(
            models.Application.student_id == student.id,
            func.lower(func.trim(models.Application.research_interest))
            == research_interest.casefold(),
        ).first()

        if existing_application:
            raise HTTPException(
                status_code=409,
                detail="An application for this research interest already exists.",
            )

        profile_values = application_data.matching_profile.model_dump()

        new_application = models.Application(
            student_id=student.id,
            research_interest=research_interest,
            status="submitted",
            **profile_values,
        )

        db.add(new_application)
        db.flush()

        db.add(
            models.AuditLog(
                entity_type="application",
                entity_id=new_application.id,
                action="application_submitted",
                old_value=None,
                new_value="submitted",
                actor="student_portal",
                notes="Research application submitted through the public student portal.",
            )
        )

        db.commit()
        db.refresh(new_application)
        db.refresh(student)

        # Trigger notification only after the application is committed.
        _trigger_application_notification(
            new_application,
            lead,
            student,
            db,
        )

        return (
            db.query(models.Application)
            .options(joinedload(models.Application.student))
            .filter(models.Application.id == new_application.id)
            .first()
        )

    except HTTPException:
        db.rollback()
        raise

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Duplicate application or database constraint conflict.",
        )


# ==========================================
# POST: LEGACY / ADMIN APPLICATION SUBMISSION
# ==========================================

@router.post(
    "/",
    response_model=schemas.ApplicationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_application(
    application_data: schemas.ApplicationCreate,
    db: Session = Depends(get_db),
):
    lead = db.query(models.Lead).filter(
        models.Lead.id == application_data.lead_id
    ).first()

    if not lead:
        raise HTTPException(
            status_code=404,
            detail="Lead not found.",
        )

    research_interest = application_data.research_interest.strip()

    if not research_interest:
        raise HTTPException(
            status_code=422,
            detail="Research interest cannot be empty.",
        )

    try:
        student = db.query(models.Student).filter(
            models.Student.lead_id == lead.id
        ).first()

        if not student:
            student = models.Student(
                lead_id=lead.id,
                student_name=lead.student_name,
                grade=lead.student_grade,
                school=application_data.school,
                timezone=application_data.timezone,
            )

            db.add(student)
            db.flush()

        existing_application = db.query(models.Application).filter(
            models.Application.student_id == student.id,
            func.lower(func.trim(models.Application.research_interest))
            == research_interest.casefold(),
        ).first()

        if existing_application:
            raise HTTPException(
                status_code=409,
                detail="An application for this research interest already exists.",
            )

        new_application = models.Application(
            student_id=student.id,
            research_interest=research_interest,
            status="submitted",
        )

        db.add(new_application)
        db.commit()

        db.refresh(new_application)
        db.refresh(student)

        _trigger_application_notification(
            new_application,
            lead,
            student,
            db,
        )

        return new_application

    except HTTPException:
        db.rollback()
        raise

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Duplicate application or database constraint conflict.",
        )


# ==========================================
# GET: VIEW ALL APPLICATIONS
# ==========================================

@router.get(
    "/",
    response_model=list[schemas.ApplicationResponse],
)
def get_applications(
    db: Session = Depends(get_db),
    application_status: str | None = Query(default=None, alias="status"),
):
    query = db.query(models.Application).options(
        joinedload(models.Application.student)
    )

    if application_status:
        query = query.filter(
            models.Application.status == application_status
        )

    return query.order_by(
        models.Application.submitted_at.desc()
    ).all()


# ==========================================
# PATCH: UPDATE APPLICATION STATUS
# ==========================================

@router.patch(
    "/{application_id}/status",
    response_model=schemas.ApplicationResponse,
)
def update_application_status(
    application_id: int,
    update_data: schemas.ApplicationStatusUpdate,
    db: Session = Depends(get_db),
):
    application = (
        db.query(models.Application)
        .options(joinedload(models.Application.student))
        .filter(models.Application.id == application_id)
        .first()
    )

    if not application:
        raise HTTPException(
            status_code=404,
            detail="Application not found.",
        )

    old_status = application.status
    new_status = update_data.status

    allowed_next_statuses = ALLOWED_TRANSITIONS.get(
        old_status,
        set(),
    )

    if new_status not in allowed_next_statuses:
        raise HTTPException(
            status_code=409,
            detail=(
                f"Invalid status transition: {old_status} -> {new_status}. "
                f"Allowed transitions: {sorted(allowed_next_statuses)}"
            ),
        )

    try:
        application.status = new_status

        db.add(
            models.AuditLog(
                entity_type="application",
                entity_id=application.id,
                action="status_changed",
                old_value=old_status,
                new_value=new_status,
                actor="demo_admin",
                notes=update_data.notes,
            )
        )

        db.commit()
        db.refresh(application)

        return application

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Unable to update application due to a database conflict.",
        )


# ==========================================
# GET: VIEW APPLICATION AUDIT HISTORY
# ==========================================

@router.get(
    "/{application_id}/history",
    response_model=list[schemas.AuditLogResponse],
)
def get_application_history(
    application_id: int,
    db: Session = Depends(get_db),
):
    application = db.query(models.Application).filter(
        models.Application.id == application_id
    ).first()

    if not application:
        raise HTTPException(
            status_code=404,
            detail="Application not found.",
        )

    return (
        db.query(models.AuditLog)
        .filter(
            models.AuditLog.entity_type == "application",
            models.AuditLog.entity_id == application_id,
        )
        .order_by(models.AuditLog.created_at.desc())
        .all()
    )
