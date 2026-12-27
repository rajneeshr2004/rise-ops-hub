
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


# ==========================================
# 1. ENROLLMENT RESPONSE
# ==========================================

class EnrollmentResponse(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: int

    assignment_id: int

    application_id: int

    student_id: int

    status: str

    enrolled_at: datetime

    activated_at: datetime | None

    completed_at: datetime | None

    created_at: datetime


# ==========================================
# 2. PAYMENT CREATION REQUEST
# ==========================================

class PaymentCreateRequest(BaseModel):

    enrollment_id: int = Field(gt=0)


# ==========================================
# 3. PAYMENT RESPONSE
# ==========================================

class PaymentResponse(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: int

    enrollment_id: int

    provider: str

    provider_payment_id: str

    amount_paise: int

    currency: str

    status: str

    created_at: datetime

    paid_at: datetime | None


# ==========================================
# 4. MOCK PAYMENT WEBHOOK REQUEST
# ==========================================

class MockPaymentWebhookRequest(BaseModel):

    provider_event_id: str = Field(
        min_length=5,
        max_length=150
    )

    provider_payment_id: str = Field(
        min_length=5,
        max_length=100
    )

    event_type: Literal[
        "payment.succeeded",
        "payment.failed"
    ]

    amount_paise: int = Field(gt=0)

    currency: str = Field(
        min_length=3,
        max_length=3
    )

    payload: dict[str, Any] = Field(
        default_factory=dict
    )

    @field_validator("currency")
    @classmethod
    def normalise_currency(cls, value):

        return value.upper().strip()
