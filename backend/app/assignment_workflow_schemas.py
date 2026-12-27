
from typing import Literal

from pydantic import BaseModel, Field


# ==========================================
# ADMIN PROPOSAL REQUEST
# ==========================================

class AssignmentProposalRequest(BaseModel):

    proposed_by: str = Field(
        default="demo_admin",
        min_length=2,
        max_length=100
    )

    notes: str | None = Field(
        default=None,
        max_length=500
    )


# ==========================================
# MENTOR / STUDENT DECISION REQUEST
# ==========================================

class AssignmentDecisionRequest(BaseModel):

    decision: Literal[
        "accept",
        "decline"
    ]

    actor: str = Field(
        min_length=2,
        max_length=100
    )

    notes: str | None = Field(
        default=None,
        max_length=500
    )
