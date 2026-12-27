
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


# ==========================================
# ONBOARDING TASK RESPONSE
# ==========================================

class OnboardingTaskResponse(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: int

    enrollment_id: int

    task_key: str

    title: str

    description: str | None

    status: str

    is_required: bool

    completed_by: str | None

    created_at: datetime

    completed_at: datetime | None


# ==========================================
# UPDATE ONBOARDING TASK
# ==========================================

class OnboardingTaskUpdate(BaseModel):

    status: Literal[
        "in_progress",
        "completed",
        "waived"
    ]

    actor: str = Field(
        min_length=2,
        max_length=100
    )

    notes: str | None = Field(
        default=None,
        max_length=500
    )
