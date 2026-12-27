
from datetime import datetime
from uuid import uuid4

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Response
)

from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app import models

from app.database import get_db

from app.payment_schemas import (
    PaymentCreateRequest,
    PaymentResponse,
    MockPaymentWebhookRequest
)

from app.onboarding_service import (
    ensure_onboarding_tasks
)


router = APIRouter(
    prefix="/api/payments",
    tags=["Payments and Webhooks"]
)


# ==========================================
# DEMO PAYMENT CONFIGURATION
# ==========================================

# Synthetic payment amount:
# 100000 paise = INR 1000
# Not RISE's actual programme fee.

DEMO_PAYMENT_AMOUNT_PAISE = 100000

DEMO_CURRENCY = "INR"


# ==========================================
# 1. CREATE MOCK PAYMENT REQUEST
# ==========================================

@router.post(
    "/",
    response_model=PaymentResponse,
    status_code=201
)
def create_payment(
    payment_data: PaymentCreateRequest,
    response: Response,
    db: Session = Depends(get_db)
):

    enrollment = db.query(
        models.Enrollment
    ).filter(
        models.Enrollment.id == payment_data.enrollment_id
    ).first()

    if not enrollment:

        raise HTTPException(
            status_code=404,
            detail="Enrollment not found."
        )

    # Return an existing pending or successful payment
    existing_payment = db.query(
        models.Payment
    ).filter(
        models.Payment.enrollment_id == enrollment.id,
        models.Payment.status.in_(
            ("pending", "paid")
        )
    ).order_by(
        models.Payment.created_at.desc()
    ).first()

    if existing_payment:

        response.status_code = 200

        return existing_payment

    if enrollment.status != "payment_pending":

        raise HTTPException(
            status_code=409,
            detail="Enrollment is not eligible for a new payment request."
        )

    new_payment = models.Payment(

        enrollment_id=enrollment.id,

        provider="mock_gateway",

        provider_payment_id=(
            f"mock_pay_{uuid4().hex}"
        ),

        amount_paise=DEMO_PAYMENT_AMOUNT_PAISE,

        currency=DEMO_CURRENCY,

        status="pending"

    )

    try:

        db.add(new_payment)

        db.commit()

        db.refresh(new_payment)

        return new_payment

    except IntegrityError:

        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Unable to create payment request."
        )


# ==========================================
# 2. GET ALL PAYMENTS
# ==========================================

@router.get(
    "/",
    response_model=list[PaymentResponse]
)
def get_payments(
    db: Session = Depends(get_db)
):

    return db.query(
        models.Payment
    ).order_by(
        models.Payment.created_at.desc()
    ).all()


# ==========================================
# 3. GET ONE PAYMENT
# ==========================================

@router.get(
    "/{payment_id}",
    response_model=PaymentResponse
)
def get_payment(
    payment_id: int,
    db: Session = Depends(get_db)
):

    payment = db.query(
        models.Payment
    ).filter(
        models.Payment.id == payment_id
    ).first()

    if not payment:

        raise HTTPException(
            status_code=404,
            detail="Payment not found."
        )

    return payment


# ==========================================
# 4. SIMULATED PAYMENT WEBHOOK
# ==========================================

@router.post(
    "/webhook/mock"
)
def process_mock_payment_webhook(
    event_data: MockPaymentWebhookRequest,
    db: Session = Depends(get_db)
):

    # --------------------------------------
    # STEP A: FIND PAYMENT
    # --------------------------------------

    payment = db.query(
        models.Payment
    ).filter(
        models.Payment.provider_payment_id
        == event_data.provider_payment_id
    ).first()

    if not payment:

        raise HTTPException(
            status_code=404,
            detail="Payment reference not found."
        )

    # --------------------------------------
    # STEP B: DUPLICATE EVENT PROTECTION
    # --------------------------------------

    existing_event = db.query(
        models.PaymentWebhookEvent
    ).filter(
        models.PaymentWebhookEvent.provider_event_id
        == event_data.provider_event_id
    ).first()

    if existing_event:

        if (

            existing_event.payment_id == payment.id

            and existing_event.event_type == event_data.event_type

            and existing_event.amount_paise == event_data.amount_paise

            and existing_event.currency == event_data.currency

        ):

            return {

                "message": "Webhook event has already been processed.",

                "duplicate": True,

                "processing_status": (
                    existing_event.processing_status
                ),

                "payment_id": payment.id,

                "payment_status": payment.status

            }

        raise HTTPException(
            status_code=409,
            detail="Webhook event ID was previously used with different details."
        )

    # --------------------------------------
    # STEP C: VALIDATE PAYMENT AMOUNT/CURRENCY
    # --------------------------------------

    validation_error = None

    if event_data.amount_paise != payment.amount_paise:

        validation_error = (
            "Payment amount does not match the generated payment request."
        )

    elif event_data.currency != payment.currency:

        validation_error = (
            "Payment currency does not match the generated payment request."
        )

    if validation_error:

        rejected_event = models.PaymentWebhookEvent(

            provider_event_id=event_data.provider_event_id,

            payment_id=payment.id,

            event_type=event_data.event_type,

            amount_paise=event_data.amount_paise,

            currency=event_data.currency,

            payload=event_data.payload,

            processing_status="rejected",

            error_message=validation_error

        )

        db.add(rejected_event)

        try:

            db.commit()

        except IntegrityError:

            db.rollback()

            raise HTTPException(
                status_code=409,
                detail="Webhook event could not be recorded."
            )

        raise HTTPException(
            status_code=409,
            detail=validation_error
        )

    # --------------------------------------
    # STEP D: FIND ENROLLMENT
    # --------------------------------------

    enrollment = db.query(
        models.Enrollment
    ).filter(
        models.Enrollment.id == payment.enrollment_id
    ).first()

    if not enrollment:

        raise HTTPException(
            status_code=404,
            detail="Associated enrollment not found."
        )

    # --------------------------------------
    # STEP E: CHECK CURRENT STATE
    # --------------------------------------

    if payment.status != "pending":

        raise HTTPException(
            status_code=409,
            detail=f"Payment is already in terminal state: {payment.status}."
        )

    if enrollment.status != "payment_pending":

        raise HTTPException(
            status_code=409,
            detail="Enrollment is not awaiting payment."
        )

    # --------------------------------------
    # STEP F: CREATE WEBHOOK EVENT
    # --------------------------------------

    webhook_event = models.PaymentWebhookEvent(

        provider_event_id=event_data.provider_event_id,

        payment_id=payment.id,

        event_type=event_data.event_type,

        amount_paise=event_data.amount_paise,

        currency=event_data.currency,

        payload=event_data.payload,

        processing_status="processed",

        processed_at=datetime.utcnow()

    )

    db.add(webhook_event)

    onboarding_tasks_created = 0

    # --------------------------------------
    # STEP G: PROCESS SUCCESS OR FAILURE
    # --------------------------------------

    if event_data.event_type == "payment.succeeded":

        payment.status = "paid"

        payment.paid_at = datetime.utcnow()

        enrollment.status = "active"

        enrollment.activated_at = datetime.utcnow()

        # Automatically generate onboarding tasks
        # inside this same database transaction.
        onboarding_tasks_created = ensure_onboarding_tasks(
            db,
            enrollment.id
        )

        # Record system audit entry
        audit_entry = models.AuditLog(

            entity_type="enrollment",

            entity_id=enrollment.id,

            action="payment_verified_enrollment_activated",

            old_value="payment_pending",

            new_value="active",

            actor="system",

            notes=(
                f"Payment verified. "
                f"{onboarding_tasks_created} onboarding "
                f"tasks generated."
            )

        )

        db.add(audit_entry)

        message = (
            "Payment verified. Enrollment activated and onboarding tasks generated."
        )

    else:

        payment.status = "failed"

        # Enrollment remains payment_pending
        message = (
            "Payment failure recorded. Enrollment remains pending."
        )

    # --------------------------------------
    # STEP H: SAVE ALL OPERATIONS TOGETHER
    # --------------------------------------

    try:

        db.commit()

        db.refresh(payment)

        db.refresh(enrollment)

    except IntegrityError:

        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Webhook processing encountered a database conflict."
        )

    return {

        "message": message,

        "duplicate": False,

        "webhook_event_id": event_data.provider_event_id,

        "payment_id": payment.id,

        "payment_status": payment.status,

        "enrollment_id": enrollment.id,

        "enrollment_status": enrollment.status,

        "onboarding_tasks_created": onboarding_tasks_created,

        "processed_at": webhook_event.processed_at

    }
