
from datetime import datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator
)

from app.matching_taxonomy import (
    SUBJECT_AREAS,
    SUBFIELDS,
    METHODOLOGIES,
    STUDENT_SKILLS,
    READINESS_LEVELS,
    MENTORING_STYLES,
    UTC_TIME_SLOTS,
    normalise_choice,
    normalise_tags
)


# ==========================================
# LEAD SCHEMAS
# ==========================================

class LeadCreate(BaseModel):

    parent_name: str = Field(min_length=2, max_length=120)

    student_name: str = Field(min_length=2, max_length=120)

    email: EmailStr

    phone: str | None = None

    student_grade: str | None = None

    research_interest: str | None = None

    source: str = "website"


class LeadResponse(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: int
    parent_name: str
    student_name: str
    email: EmailStr

    phone: str | None
    student_grade: str | None
    research_interest: str | None

    source: str
    status: str
    created_at: datetime


# ==========================================
# STUDENT SCHEMAS
# ==========================================

class StudentResponse(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: int
    student_name: str
    grade: str | None
    school: str | None
    timezone: str


# ==========================================
# APPLICATION SCHEMAS
# ==========================================

class ApplicationCreate(BaseModel):

    lead_id: int = Field(gt=0)

    research_interest: str = Field(
        min_length=3,
        max_length=200
    )

    school: str | None = None

    timezone: str = "Asia/Kolkata"


class ApplicationResponse(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: int
    student_id: int
    research_interest: str
    status: str
    submitted_at: datetime

    student: StudentResponse

    # Structured matching profile
    subject_area: str | None = None
    subfield: str | None = None
    proposed_topic: str | None = None

    methodology_preferences: list[str] = Field(
        default_factory=list
    )

    readiness_level: str | None = None

    student_skills: list[str] = Field(
        default_factory=list
    )

    preferred_utc_slots: list[str] = Field(
        default_factory=list
    )

    mentoring_style_preferences: list[str] = Field(
        default_factory=list
    )


# ==========================================
# APPLICATION STATUS SCHEMAS
# ==========================================

class ApplicationStatusUpdate(BaseModel):

    status: Literal[
        "under_review",
        "shortlisted",
        "rejected",
        "information_required"
    ]

    notes: str | None = Field(
        default=None,
        max_length=500
    )


# ==========================================
# APPLICATION MATCHING PROFILE UPDATE
# ==========================================

class ApplicationMatchingProfileUpdate(BaseModel):

    subject_area: str | None = None

    subfield: str | None = None

    proposed_topic: str | None = Field(
        default=None,
        min_length=10,
        max_length=1000
    )

    methodology_preferences: list[str] | None = None

    readiness_level: str | None = None

    student_skills: list[str] | None = None

    preferred_utc_slots: list[str] | None = None

    mentoring_style_preferences: list[str] | None = None

    @field_validator("subject_area")
    @classmethod
    def validate_subject(cls, value):

        if value is None:
            return value

        return normalise_choice(
            value,
            SUBJECT_AREAS,
            "subject area"
        )

    @field_validator("subfield")
    @classmethod
    def validate_subfield(cls, value):

        if value is None:
            return value

        return normalise_choice(
            value,
            SUBFIELDS,
            "subfield"
        )

    @field_validator("readiness_level")
    @classmethod
    def validate_readiness(cls, value):

        if value is None:
            return value

        return normalise_choice(
            value,
            READINESS_LEVELS,
            "readiness level"
        )

    @field_validator("methodology_preferences")
    @classmethod
    def validate_methods(cls, value):

        if value is None:
            return value

        return normalise_tags(
            value,
            METHODOLOGIES,
            "methodology"
        )

    @field_validator("student_skills")
    @classmethod
    def validate_skills(cls, value):

        if value is None:
            return value

        return normalise_tags(
            value,
            STUDENT_SKILLS,
            "student skill"
        )

    @field_validator("preferred_utc_slots")
    @classmethod
    def validate_slots(cls, value):

        if value is None:
            return value

        return normalise_tags(
            value,
            UTC_TIME_SLOTS,
            "UTC time slot"
        )

    @field_validator("mentoring_style_preferences")
    @classmethod
    def validate_styles(cls, value):

        if value is None:
            return value

        return normalise_tags(
            value,
            MENTORING_STYLES,
            "mentoring style"
        )

    @field_validator("proposed_topic")
    @classmethod
    def clean_topic(cls, value):

        if value is None:
            return value

        value = value.strip()

        if not value:
            raise ValueError(
                "Proposed research topic cannot be empty."
            )

        return value


# ==========================================
# AUDIT LOG SCHEMAS
# ==========================================

class AuditLogResponse(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: int
    entity_type: str
    entity_id: int
    action: str

    old_value: str | None
    new_value: str | None

    actor: str
    notes: str | None

    created_at: datetime


# ==========================================
# MENTOR SCHEMAS
# ==========================================

class MentorCreate(BaseModel):

    name: str = Field(min_length=2, max_length=120)

    email: EmailStr

    expertise: str = Field(
        min_length=3,
        max_length=500
    )

    timezone: str = "Asia/Kolkata"

    max_students: int = Field(
        default=3,
        ge=1,
        le=50
    )

    is_available: bool = True

    is_active: bool = True


class MentorUpdate(BaseModel):

    name: str | None = Field(
        default=None,
        min_length=2,
        max_length=120
    )

    expertise: str | None = Field(
        default=None,
        min_length=3,
        max_length=500
    )

    timezone: str | None = None

    max_students: int | None = Field(
        default=None,
        ge=1,
        le=50
    )

    is_available: bool | None = None

    is_active: bool | None = None


class MentorResponse(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: EmailStr
    expertise: str

    timezone: str
    max_students: int

    is_available: bool
    is_active: bool

    created_at: datetime

    # Structured mentor profile
    subject_areas: list[str] = Field(
        default_factory=list
    )

    subfields: list[str] = Field(
        default_factory=list
    )

    methodology_expertise: list[str] = Field(
        default_factory=list
    )

    supported_readiness_levels: list[str] = Field(
        default_factory=list
    )

    available_utc_slots: list[str] = Field(
        default_factory=list
    )

    mentoring_styles: list[str] = Field(
        default_factory=list
    )


# ==========================================
# MENTOR MATCHING PROFILE UPDATE
# ==========================================

class MentorMatchingProfileUpdate(BaseModel):

    subject_areas: list[str] | None = None

    subfields: list[str] | None = None

    methodology_expertise: list[str] | None = None

    supported_readiness_levels: list[str] | None = None

    available_utc_slots: list[str] | None = None

    mentoring_styles: list[str] | None = None

    @field_validator("subject_areas")
    @classmethod
    def validate_subjects(cls, value):

        if value is None:
            return value

        return normalise_tags(
            value,
            SUBJECT_AREAS,
            "subject area"
        )

    @field_validator("subfields")
    @classmethod
    def validate_subfields(cls, value):

        if value is None:
            return value

        return normalise_tags(
            value,
            SUBFIELDS,
            "subfield"
        )

    @field_validator("methodology_expertise")
    @classmethod
    def validate_methods(cls, value):

        if value is None:
            return value

        return normalise_tags(
            value,
            METHODOLOGIES,
            "methodology"
        )

    @field_validator("supported_readiness_levels")
    @classmethod
    def validate_levels(cls, value):

        if value is None:
            return value

        return normalise_tags(
            value,
            READINESS_LEVELS,
            "readiness level"
        )

    @field_validator("available_utc_slots")
    @classmethod
    def validate_slots(cls, value):

        if value is None:
            return value

        return normalise_tags(
            value,
            UTC_TIME_SLOTS,
            "UTC time slot"
        )

    @field_validator("mentoring_styles")
    @classmethod
    def validate_styles(cls, value):

        if value is None:
            return value

        return normalise_tags(
            value,
            MENTORING_STYLES,
            "mentoring style"
        )


# ==========================================
# PUBLIC STUDENT APPLICATION PORTAL SCHEMAS
# ==========================================

class PublicStudentMatchingProfile(ApplicationMatchingProfileUpdate):
    """Required matching details collected through the student portal."""

    subject_area: str = Field(min_length=2, max_length=100)
    subfield: str = Field(min_length=2, max_length=150)
    proposed_topic: str = Field(min_length=10, max_length=1000)
    methodology_preferences: list[str] = Field(min_length=1)
    readiness_level: str = Field(min_length=3, max_length=20)
    preferred_utc_slots: list[str] = Field(min_length=1)
    mentoring_style_preferences: list[str] = Field(min_length=1)


class PublicApplicationCreate(ApplicationCreate):
    """Application submission tied to an existing enquiry and guardian email."""

    parent_email: EmailStr
    matching_profile: PublicStudentMatchingProfile
