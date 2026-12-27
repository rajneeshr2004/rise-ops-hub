
from datetime import datetime

from fastapi import (
    APIRouter,
    Depends,
    HTTPException
)

from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from app import models
from app.database import get_db

from app.assignment_workflow_schemas import (
    AssignmentProposalRequest,
    AssignmentDecisionRequest
)


router = APIRouter(
    prefix="/api/assignments",
    tags=["Assignment Confirmation Workflow"]
)


ACTIVE_STATUSES = (
    "proposed",
    "confirmed"
)


# ==========================================
# HELPER 1: LOAD ASSIGNMENT
# ==========================================

def load_assignment(assignment_id: int, db: Session):

    assignment = (
        db.query(models.Assignment)
        .options(
            joinedload(models.Assignment.mentor),
            joinedload(models.Assignment.application)
        )
        .filter(
            models.Assignment.id == assignment_id
        )
        .first()
    )

    if not assignment:

        raise HTTPException(
            status_code=404,
            detail="Assignment not found."
        )

    return assignment


# ==========================================
# HELPER 2: COUNT ACTIVE MENTOR ASSIGNMENTS
# ==========================================

def count_active_assignments(
    mentor_id: int,
    db: Session
):

    return db.query(
        func.count(models.Assignment.id)
    ).filter(
        models.Assignment.mentor_id == mentor_id,
        models.Assignment.status.in_(ACTIVE_STATUSES)
    ).scalar() or 0


# ==========================================
# HELPER 3: SERIALIZE ASSIGNMENT
# ==========================================

def serialize_assignment(assignment, db: Session):

    mentor = assignment.mentor

    used_capacity = count_active_assignments(
        mentor.id,
        db
    )

    remaining_capacity = max(
        0,
        mentor.max_students - used_capacity
    )

    return {

        "assignment_id": assignment.id,

        "application_id": assignment.application_id,

        "status": assignment.status,

        "mentor": {

            "id": mentor.id,

            "name": mentor.name,

            "email": mentor.email,

            "expertise": mentor.expertise

        },

        "scores": {

            "subject": assignment.subject_score,

            "methodology": assignment.methodology_score,

            "readiness": assignment.readiness_score,

            "schedule": assignment.schedule_score,

            "mentoring_style": assignment.mentoring_style_score,

            "total": assignment.total_score

        },

        "mentor_capacity": {

            "maximum": mentor.max_students,

            "currently_reserved": used_capacity,

            "remaining": remaining_capacity

        },

        "confirmations": {

            "mentor_confirmed_at": assignment.mentor_confirmed_at,

            "student_guardian_confirmed_at": (
                assignment.student_guardian_confirmed_at
            ),

            "confirmed_at": assignment.confirmed_at

        },

        "proposed_by": assignment.proposed_by,

        "proposed_at": assignment.proposed_at,

        "match_explanation": assignment.match_explanation,

        "decline_reason": assignment.decline_reason,

        "created_at": assignment.created_at,

        "updated_at": assignment.updated_at

    }


# ==========================================
# HELPER 4: CREATE AUDIT ENTRY
# ==========================================

def create_audit_entry(
    db: Session,
    assignment_id: int,
    action: str,
    old_value: str,
    new_value: str,
    actor: str,
    notes: str | None
):

    entry = models.AuditLog(

        entity_type="assignment",

        entity_id=assignment_id,

        action=action,

        old_value=old_value,

        new_value=new_value,

        actor=actor,

        notes=notes

    )

    db.add(entry)


# ==========================================
# 1. ADMIN PROPOSES A MENTOR
# ==========================================

@router.post(
    "/{assignment_id}/propose"
)
def propose_mentor(
    assignment_id: int,
    request_data: AssignmentProposalRequest,
    db: Session = Depends(get_db)
):

    assignment = load_assignment(
        assignment_id,
        db
    )

    # Only suggested records can be proposed
    if assignment.status != "suggested":

        raise HTTPException(
            status_code=409,
            detail="Only suggested assignments can be proposed."
        )

    application = assignment.application

    mentor = assignment.mentor

    # Application must remain shortlisted
    if application.status != "shortlisted":

        raise HTTPException(
            status_code=409,
            detail="Application is no longer shortlisted."
        )

    # Mentor must remain active and available
    if not mentor.is_active or not mentor.is_available:

        raise HTTPException(
            status_code=409,
            detail="Mentor is inactive or unavailable."
        )

    # Ensure another active mentor is not already
    # proposed or confirmed for this application
    existing_active = db.query(
        models.Assignment
    ).filter(
        models.Assignment.application_id == application.id,
        models.Assignment.id != assignment.id,
        models.Assignment.status.in_(ACTIVE_STATUSES)
    ).first()

    if existing_active:

        raise HTTPException(
            status_code=409,
            detail="This application already has an active mentor assignment."
        )

    # Check current capacity
    current_count = count_active_assignments(
        mentor.id,
        db
    )

    if current_count >= mentor.max_students:

        raise HTTPException(
            status_code=409,
            detail="Mentor has reached maximum capacity."
        )

    try:

        # Reserve mentor capacity by changing status
        assignment.status = "proposed"

        assignment.proposed_by = request_data.proposed_by

        assignment.proposed_at = datetime.utcnow()

        create_audit_entry(
            db=db,
            assignment_id=assignment.id,
            action="mentor_assignment_proposed",
            old_value="suggested",
            new_value="proposed",
            actor=request_data.proposed_by,
            notes=request_data.notes
        )

        # Preserve other suggestions as historical records
        other_suggestions = db.query(
            models.Assignment
        ).filter(
            models.Assignment.application_id == application.id,
            models.Assignment.id != assignment.id,
            models.Assignment.status == "suggested"
        ).all()

        for other in other_suggestions:

            other.status = "not_selected"

        db.commit()

        db.refresh(assignment)

        return {

            "message": "Mentor successfully proposed.",

            "assignment": serialize_assignment(
                assignment,
                db
            )

        }

    except IntegrityError:

        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Assignment proposal conflicts with an existing active assignment."
        )


# ==========================================
# 2. MENTOR ACCEPTS OR DECLINES
# ==========================================

@router.post(
    "/{assignment_id}/mentor-response"
)
def mentor_response(
    assignment_id: int,
    request_data: AssignmentDecisionRequest,
    db: Session = Depends(get_db)
):

    assignment = load_assignment(
        assignment_id,
        db
    )

    if assignment.status != "proposed":

        raise HTTPException(
            status_code=409,
            detail="Only proposed assignments can receive mentor responses."
        )

    if request_data.decision == "accept":

        if assignment.mentor_confirmed_at is not None:

            raise HTTPException(
                status_code=409,
                detail="Mentor has already accepted this assignment."
            )

        assignment.mentor_confirmed_at = datetime.utcnow()

        action = "mentor_accepted"

        old_value = "pending"

        new_value = "accepted"

    else:

        assignment.status = "declined"

        assignment.decline_reason = (
            request_data.notes or "Mentor declined the proposal."
        )

        action = "mentor_declined"

        old_value = "proposed"

        new_value = "declined"

    # Record mentor decision
    create_audit_entry(
        db=db,
        assignment_id=assignment.id,
        action=action,
        old_value=old_value,
        new_value=new_value,
        actor=request_data.actor,
        notes=request_data.notes
    )

    # If both sides have accepted, finalise the assignment
    if (
        assignment.status == "proposed"
        and assignment.mentor_confirmed_at is not None
        and assignment.student_guardian_confirmed_at is not None
    ):

        assignment.status = "confirmed"

        assignment.confirmed_at = datetime.utcnow()

        create_audit_entry(
            db=db,
            assignment_id=assignment.id,
            action="assignment_confirmed",
            old_value="proposed",
            new_value="confirmed",
            actor="system",
            notes="Both mentor and student/guardian accepted."
        )

    try:

        db.commit()

        db.refresh(assignment)

        return {

            "message": "Mentor response recorded.",

            "assignment": serialize_assignment(
                assignment,
                db
            )

        }

    except IntegrityError:

        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="A database conflict occurred while recording mentor response."
        )


# ==========================================
# 3. STUDENT / GUARDIAN ACCEPTS OR DECLINES
# ==========================================

@router.post(
    "/{assignment_id}/student-guardian-response"
)
def student_guardian_response(
    assignment_id: int,
    request_data: AssignmentDecisionRequest,
    db: Session = Depends(get_db)
):

    assignment = load_assignment(
        assignment_id,
        db
    )

    if assignment.status != "proposed":

        raise HTTPException(
            status_code=409,
            detail="Only proposed assignments can receive student/guardian responses."
        )

    if request_data.decision == "accept":

        if assignment.student_guardian_confirmed_at is not None:

            raise HTTPException(
                status_code=409,
                detail="Student/guardian has already accepted this assignment."
            )

        assignment.student_guardian_confirmed_at = datetime.utcnow()

        action = "student_guardian_accepted"

        old_value = "pending"

        new_value = "accepted"

    else:

        assignment.status = "declined"

        assignment.decline_reason = (
            request_data.notes
            or "Student/guardian declined the proposal."
        )

        action = "student_guardian_declined"

        old_value = "proposed"

        new_value = "declined"

    # Record student/guardian response
    create_audit_entry(
        db=db,
        assignment_id=assignment.id,
        action=action,
        old_value=old_value,
        new_value=new_value,
        actor=request_data.actor,
        notes=request_data.notes
    )

    # Both sides have accepted
    if (
        assignment.status == "proposed"
        and assignment.mentor_confirmed_at is not None
        and assignment.student_guardian_confirmed_at is not None
    ):

        assignment.status = "confirmed"

        assignment.confirmed_at = datetime.utcnow()

        create_audit_entry(
            db=db,
            assignment_id=assignment.id,
            action="assignment_confirmed",
            old_value="proposed",
            new_value="confirmed",
            actor="system",
            notes="Both mentor and student/guardian accepted."
        )

    try:

        db.commit()

        db.refresh(assignment)

        return {

            "message": "Student/guardian response recorded.",

            "assignment": serialize_assignment(
                assignment,
                db
            )

        }

    except IntegrityError:

        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="A database conflict occurred while recording student/guardian response."
        )


# ==========================================
# 4. GET MENTOR CAPACITY
# ==========================================

@router.get(
    "/mentor-capacity/{mentor_id}"
)
def get_mentor_capacity(
    mentor_id: int,
    db: Session = Depends(get_db)
):

    mentor = db.query(
        models.Mentor
    ).filter(
        models.Mentor.id == mentor_id
    ).first()

    if not mentor:

        raise HTTPException(
            status_code=404,
            detail="Mentor not found."
        )

    reserved = count_active_assignments(
        mentor_id,
        db
    )

    remaining = max(
        0,
        mentor.max_students - reserved
    )

    return {

        "mentor_id": mentor.id,

        "mentor_name": mentor.name,

        "maximum_students": mentor.max_students,

        "reserved_slots": reserved,

        "remaining_capacity": remaining,

        "is_available": mentor.is_available,

        "is_active": mentor.is_active

    }


# ==========================================
# 5. GET ASSIGNMENT HISTORY
# ==========================================

@router.get(
    "/{assignment_id}/history"
)
def get_assignment_history(
    assignment_id: int,
    db: Session = Depends(get_db)
):

    assignment = db.query(
        models.Assignment
    ).filter(
        models.Assignment.id == assignment_id
    ).first()

    if not assignment:

        raise HTTPException(
            status_code=404,
            detail="Assignment not found."
        )

    history = db.query(
        models.AuditLog
    ).filter(
        models.AuditLog.entity_type == "assignment",
        models.AuditLog.entity_id == assignment_id
    ).order_by(
        models.AuditLog.created_at.asc()
    ).all()

    return [

        {

            "id": item.id,

            "action": item.action,

            "old_value": item.old_value,

            "new_value": item.new_value,

            "actor": item.actor,

            "notes": item.notes,

            "created_at": item.created_at

        }

        for item in history

    ]
