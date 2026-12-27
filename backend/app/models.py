
from datetime import datetime

from sqlalchemy import (
    Column,
    Integer,
    String,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    Text,
    Boolean,
    JSON,
    Float,
    Index,
    text
)

from sqlalchemy.orm import relationship

from app.database import Base


# ==========================================
# 1. LEAD MODEL
# ==========================================

class Lead(Base):

    __tablename__ = "leads"

    __table_args__ = (
        UniqueConstraint(
            "email",
            "student_name",
            name="uq_lead_parent_student"
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    parent_name = Column(String(120), nullable=False)
    student_name = Column(String(120), nullable=False)
    email = Column(String(255), nullable=False, index=True)
    phone = Column(String(30), nullable=True)
    student_grade = Column(String(30), nullable=True)
    research_interest = Column(String(150), nullable=True)

    source = Column(String(50), default="website")
    status = Column(String(30), default="new", nullable=False)

    created_at = Column(
        DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    student = relationship(
        "Student",
        back_populates="lead",
        uselist=False,
        cascade="all, delete-orphan"
    )


# ==========================================
# 2. STUDENT MODEL
# ==========================================

class Student(Base):

    __tablename__ = "students"

    id = Column(Integer, primary_key=True, index=True)

    lead_id = Column(
        Integer,
        ForeignKey("leads.id"),
        unique=True,
        nullable=False
    )

    student_name = Column(String(120), nullable=False)
    grade = Column(String(30), nullable=True)
    school = Column(String(150), nullable=True)

    timezone = Column(
        String(80),
        default="Asia/Kolkata"
    )

    created_at = Column(
        DateTime,
        default=datetime.utcnow
    )

    lead = relationship(
        "Lead",
        back_populates="student"
    )

    applications = relationship(
        "Application",
        back_populates="student",
        cascade="all, delete-orphan"
    )


# ==========================================
# 3. APPLICATION MODEL
# ==========================================

class Application(Base):

    __tablename__ = "applications"

    __table_args__ = (
        UniqueConstraint(
            "student_id",
            "research_interest",
            name="uq_student_research_application"
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    student_id = Column(
        Integer,
        ForeignKey("students.id"),
        nullable=False
    )

    research_interest = Column(String(200), nullable=False)

    status = Column(
        String(40),
        default="submitted",
        nullable=False
    )

    submitted_at = Column(
        DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    # Structured student matching profile

    subject_area = Column(String(100), nullable=True)

    subfield = Column(String(150), nullable=True)

    proposed_topic = Column(Text, nullable=True)

    methodology_preferences = Column(
        JSON,
        nullable=False,
        default=list
    )

    readiness_level = Column(String(20), nullable=True)

    student_skills = Column(
        JSON,
        nullable=False,
        default=list
    )

    preferred_utc_slots = Column(
        JSON,
        nullable=False,
        default=list
    )

    mentoring_style_preferences = Column(
        JSON,
        nullable=False,
        default=list
    )

    student = relationship(
        "Student",
        back_populates="applications"
    )


# ==========================================
# 4. AUDIT LOG MODEL
# ==========================================

class AuditLog(Base):

    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)

    entity_type = Column(String(50), nullable=False)
    entity_id = Column(Integer, nullable=False)

    action = Column(String(100), nullable=False)

    old_value = Column(String(100), nullable=True)
    new_value = Column(String(100), nullable=True)

    actor = Column(
        String(100),
        default="demo_admin",
        nullable=False
    )

    notes = Column(Text, nullable=True)

    created_at = Column(
        DateTime,
        default=datetime.utcnow,
        nullable=False
    )


# ==========================================
# 5. MENTOR MODEL
# ==========================================

class Mentor(Base):

    __tablename__ = "mentors"

    id = Column(Integer, primary_key=True, index=True)

    name = Column(String(120), nullable=False)

    email = Column(
        String(255),
        unique=True,
        nullable=False,
        index=True
    )

    expertise = Column(String(500), nullable=False)

    timezone = Column(
        String(80),
        default="Asia/Kolkata",
        nullable=False
    )

    max_students = Column(
        Integer,
        default=3,
        nullable=False
    )

    is_available = Column(
        Boolean,
        default=True,
        nullable=False
    )

    is_active = Column(
        Boolean,
        default=True,
        nullable=False
    )

    created_at = Column(
        DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    # Structured mentor matching profile

    subject_areas = Column(
        JSON,
        nullable=False,
        default=list
    )

    subfields = Column(
        JSON,
        nullable=False,
        default=list
    )

    methodology_expertise = Column(
        JSON,
        nullable=False,
        default=list
    )

    supported_readiness_levels = Column(
        JSON,
        nullable=False,
        default=list
    )

    available_utc_slots = Column(
        JSON,
        nullable=False,
        default=list
    )

    mentoring_styles = Column(
        JSON,
        nullable=False,
        default=list
    )


# ==========================================
# 6. ASSIGNMENT MODEL
# ==========================================

class Assignment(Base):

    __tablename__ = "assignments"

    __table_args__ = (

        # One recommendation record for a particular
        # application-mentor combination.
        UniqueConstraint(
            "application_id",
            "mentor_id",
            name="uq_assignment_application_mentor"
        ),

        # An application can have only one active
        # proposed or confirmed mentor.
        Index(
            "uq_one_active_assignment_per_application",
            "application_id",
            unique=True,
            sqlite_where=text(
                "status IN ('proposed', 'confirmed')"
            ),
            postgresql_where=text(
                "status IN ('proposed', 'confirmed')"
            )
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    application_id = Column(
        Integer,
        ForeignKey("applications.id"),
        nullable=False,
        index=True
    )

    mentor_id = Column(
        Integer,
        ForeignKey("mentors.id"),
        nullable=False,
        index=True
    )

    # Five compatibility scores

    subject_score = Column(
        Float,
        default=0,
        nullable=False
    )

    methodology_score = Column(
        Float,
        default=0,
        nullable=False
    )

    readiness_score = Column(
        Float,
        default=0,
        nullable=False
    )

    schedule_score = Column(
        Float,
        default=0,
        nullable=False
    )

    mentoring_style_score = Column(
        Float,
        default=0,
        nullable=False
    )

    total_score = Column(
        Float,
        default=0,
        nullable=False
    )

    # Structured explanation of the match
    match_explanation = Column(
        JSON,
        nullable=False,
        default=dict
    )

    # suggested / proposed / confirmed /
    # declined / cancelled

    status = Column(
        String(30),
        default="suggested",
        nullable=False,
        index=True
    )

    proposed_by = Column(
        String(100),
        nullable=True
    )

    proposed_at = Column(
        DateTime,
        nullable=True
    )

    mentor_confirmed_at = Column(
        DateTime,
        nullable=True
    )

    student_guardian_confirmed_at = Column(
        DateTime,
        nullable=True
    )

    confirmed_at = Column(
        DateTime,
        nullable=True
    )

    decline_reason = Column(
        Text,
        nullable=True
    )

    created_at = Column(
        DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    updated_at = Column(
        DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False
    )

    # Relationships

    application = relationship(
        "Application"
    )

    mentor = relationship(
        "Mentor"
    )

# ==========================================
# 7. ENROLLMENT MODEL
# ==========================================

class Enrollment(Base):

    __tablename__ = "enrollments"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    # One enrollment per confirmed assignment
    assignment_id = Column(
        Integer,
        ForeignKey("assignments.id"),
        unique=True,
        nullable=False
    )

    application_id = Column(
        Integer,
        ForeignKey("applications.id"),
        nullable=False
    )

    student_id = Column(
        Integer,
        ForeignKey("students.id"),
        nullable=False
    )

    # payment_pending / active / on_hold /
    # completed / cancelled
    status = Column(
        String(30),
        default="payment_pending",
        nullable=False
    )

    enrolled_at = Column(
        DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    activated_at = Column(
        DateTime,
        nullable=True
    )

    completed_at = Column(
        DateTime,
        nullable=True
    )

    created_at = Column(
        DateTime,
        default=datetime.utcnow,
        nullable=False
    )


# ==========================================
# 8. PAYMENT MODEL
# ==========================================

class Payment(Base):

    __tablename__ = "payments"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    enrollment_id = Column(
        Integer,
        ForeignKey("enrollments.id"),
        nullable=False,
        index=True
    )

    # Synthetic payment provider
    provider = Column(
        String(50),
        default="mock_gateway",
        nullable=False
    )

    # Unique reference generated by our system
    provider_payment_id = Column(
        String(100),
        unique=True,
        nullable=False
    )

    # Store monetary values in paise to avoid
    # floating-point currency errors.
    amount_paise = Column(
        Integer,
        nullable=False
    )

    currency = Column(
        String(3),
        default="INR",
        nullable=False
    )

    # created / pending / paid / failed / refunded
    status = Column(
        String(30),
        default="created",
        nullable=False
    )

    created_at = Column(
        DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    paid_at = Column(
        DateTime,
        nullable=True
    )


# ==========================================
# 9. PAYMENT WEBHOOK EVENT MODEL
# ==========================================

class PaymentWebhookEvent(Base):

    __tablename__ = "payment_webhook_events"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    # Unique provider event ID enables
    # duplicate-event prevention.
    provider_event_id = Column(
        String(150),
        unique=True,
        nullable=False,
        index=True
    )

    payment_id = Column(
        Integer,
        ForeignKey("payments.id"),
        nullable=False
    )

    event_type = Column(
        String(50),
        nullable=False
    )

    amount_paise = Column(
        Integer,
        nullable=False
    )

    currency = Column(
        String(3),
        nullable=False
    )

    payload = Column(
        JSON,
        nullable=False,
        default=dict
    )

    processing_status = Column(
        String(30),
        default="processed",
        nullable=False
    )

    error_message = Column(
        Text,
        nullable=True
    )

    received_at = Column(
        DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    processed_at = Column(
        DateTime,
        nullable=True
    )


# ==========================================
# 10. ONBOARDING TASK MODEL
# ==========================================

class OnboardingTask(Base):

    __tablename__ = "onboarding_tasks"

    __table_args__ = (

        UniqueConstraint(
            "enrollment_id",
            "task_key",
            name="uq_enrollment_task"
        ),

    )

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    enrollment_id = Column(
        Integer,
        ForeignKey("enrollments.id"),
        nullable=False,
        index=True
    )

    # Example: profile_completion
    task_key = Column(
        String(100),
        nullable=False
    )

    title = Column(
        String(150),
        nullable=False
    )

    description = Column(
        Text,
        nullable=True
    )

    # pending / in_progress / completed / waived
    status = Column(
        String(30),
        default="pending",
        nullable=False
    )

    is_required = Column(
        Boolean,
        default=True,
        nullable=False
    )

    completed_by = Column(
        String(100),
        nullable=True
    )

    created_at = Column(
        DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    completed_at = Column(
        DateTime,
        nullable=True
    )
