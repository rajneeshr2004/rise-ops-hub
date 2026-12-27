
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query
)

from sqlalchemy import func
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app import models
from app.database import get_db

from app.matching_engine import (
    assess_mentor,
    validate_application_profile,
    CAPACITY_STATUSES
)


router = APIRouter(
    prefix="/api/assignments",
    tags=["Mentor Matching and Assignments"]
)


# ==========================================
# HELPER: GET ACTIVE MENTOR CAPACITY COUNTS
# ==========================================

def get_active_assignment_counts(db: Session):

    records = (
        db.query(
            models.Assignment.mentor_id,
            func.count(models.Assignment.id)
        )
        .filter(
            models.Assignment.status.in_(
                tuple(CAPACITY_STATUSES)
            )
        )
        .group_by(
            models.Assignment.mentor_id
        )
        .all()
    )

    return {
        mentor_id: count
        for mentor_id, count in records
    }


# ==========================================
# HELPER: SERIALIZE ASSIGNMENT
# ==========================================

def serialize_assignment(assignment):

    mentor = assignment.mentor

    return {

        "assignment_id": assignment.id,

        "application_id": assignment.application_id,

        "status": assignment.status,

        "mentor": {

            "id": mentor.id,

            "name": mentor.name,

            "email": mentor.email,

            "expertise": mentor.expertise,

            "subject_areas": mentor.subject_areas,

            "subfields": mentor.subfields,

            "timezone": mentor.timezone
        },

        "scores": {

            "subject": assignment.subject_score,

            "methodology": assignment.methodology_score,

            "readiness": assignment.readiness_score,

            "schedule": assignment.schedule_score,

            "mentoring_style": assignment.mentoring_style_score,

            "total": assignment.total_score
        },

        "match_explanation": assignment.match_explanation,

        "created_at": assignment.created_at
    }


# ==========================================
# 1. GET ELIGIBILITY ASSESSMENT
# ==========================================

@router.get(
    "/eligibility/{application_id}"
)
def get_mentor_eligibility(
    application_id: int,
    db: Session = Depends(get_db)
):

    # Find application
    application = db.query(
        models.Application
    ).filter(
        models.Application.id == application_id
    ).first()

    if not application:

        raise HTTPException(
            status_code=404,
            detail="Application not found."
        )

    # Check application status
    if application.status != "shortlisted":

        raise HTTPException(
            status_code=409,
            detail="Only shortlisted applications are eligible for mentor matching."
        )

    # Verify student research profile
    missing_fields = validate_application_profile(
        application
    )

    if missing_fields:

        raise HTTPException(
            status_code=409,
            detail={
                "message": "Student matching profile is incomplete.",
                "missing_fields": missing_fields
            }
        )

    # Retrieve all mentors
    mentors = db.query(
        models.Mentor
    ).order_by(
        models.Mentor.name.asc()
    ).all()

    # Retrieve current mentor occupancy
    active_counts = get_active_assignment_counts(db)

    results = []

    for mentor in mentors:

        active_count = active_counts.get(
            mentor.id,
            0
        )

        assessment = assess_mentor(
            application,
            mentor,
            active_count
        )

        results.append({

            "mentor_id": mentor.id,

            "mentor_name": mentor.name,

            **assessment

        })

    # Eligible mentors first, ranked by their scores
    results.sort(
        key=lambda item: (
            not item["eligible"],
            -item.get("total_score", 0),
            item["mentor_name"].lower()
        )
    )

    eligible_count = sum(
        1
        for item in results
        if item["eligible"]
    )

    return {

        "application_id": application.id,

        "student_name": application.student.student_name,

        "research_interest": application.research_interest,

        "eligible_mentors": eligible_count,

        "ineligible_mentors": len(results) - eligible_count,

        "results": results

    }


# ==========================================
# 2. POST: GENERATE MENTOR RECOMMENDATIONS
# ==========================================

@router.post(
    "/suggest"
)
def suggest_mentors(
    application_id: int = Query(gt=0),

    max_suggestions: int = Query(
        default=5,
        ge=1,
        le=10
    ),

    db: Session = Depends(get_db)
):

    # Find application
    application = db.query(
        models.Application
    ).filter(
        models.Application.id == application_id
    ).first()

    if not application:

        raise HTTPException(
            status_code=404,
            detail="Application not found."
        )

    # Only shortlisted applications are accepted
    if application.status != "shortlisted":

        raise HTTPException(
            status_code=409,
            detail="Application must be shortlisted before mentor matching."
        )

    # Check student profile completeness
    missing_fields = validate_application_profile(
        application
    )

    if missing_fields:

        raise HTTPException(
            status_code=409,
            detail={
                "message": "Student matching profile is incomplete.",
                "missing_fields": missing_fields
            }
        )

    # Check existing active application assignment
    active_application_assignment = db.query(
        models.Assignment
    ).filter(
        models.Assignment.application_id == application.id,
        models.Assignment.status.in_(
            ("proposed", "confirmed")
        )
    ).first()

    if active_application_assignment:

        raise HTTPException(
            status_code=409,
            detail="An active mentor assignment already exists for this application."
        )

    # Retrieve mentors
    mentors = db.query(
        models.Mentor
    ).all()

    # Get mentor occupancy
    active_counts = get_active_assignment_counts(db)

    # Evaluate every mentor
    candidates = []

    for mentor in mentors:

        active_count = active_counts.get(
            mentor.id,
            0
        )

        assessment = assess_mentor(
            application,
            mentor,
            active_count
        )

        if assessment["eligible"]:

            candidates.append({

                "mentor": mentor,

                "assessment": assessment

            })

    # Sort by compatibility score
    candidates.sort(
        key=lambda item: (
            -item["assessment"]["total_score"],
            item["mentor"].name.lower()
        )
    )

    # Load existing recommendation records
    previous_records = db.query(
        models.Assignment
    ).filter(
        models.Assignment.application_id == application.id
    ).all()

    records_by_mentor = {

        record.mentor_id: record

        for record in previous_records

    }

    # Existing declined or cancelled matches are not
    # automatically recommended again.
    candidates = [

        candidate

        for candidate in candidates

        if (

            candidate["mentor"].id not in records_by_mentor

            or records_by_mentor[
                candidate["mentor"].id
            ].status not in {"declined", "cancelled"}

        )

    ]

    selected_candidates = candidates[
        :max_suggestions
    ]

    selected_mentor_ids = set()
    saved_assignments = []

    try:

        # Save or refresh recommendations
        for candidate in selected_candidates:

            mentor = candidate["mentor"]

            assessment = candidate["assessment"]

            existing_record = records_by_mentor.get(
                mentor.id
            )

            if existing_record:

                assignment = existing_record

                # Existing record must not already be active
                if assignment.status in {
                    "proposed",
                    "confirmed"
                }:

                    continue

                assignment.status = "suggested"

            else:

                assignment = models.Assignment(

                    application_id=application.id,

                    mentor_id=mentor.id,

                    status="suggested"

                )

                db.add(assignment)

            # Update all score components
            assignment.subject_score = (
                assessment["subject_score"]
            )

            assignment.methodology_score = (
                assessment["methodology_score"]
            )

            assignment.readiness_score = (
                assessment["readiness_score"]
            )

            assignment.schedule_score = (
                assessment["schedule_score"]
            )

            assignment.mentoring_style_score = (
                assessment["mentoring_style_score"]
            )

            assignment.total_score = (
                assessment["total_score"]
            )

            assignment.match_explanation = (
                assessment["match_explanation"]
            )

            selected_mentor_ids.add(mentor.id)

            saved_assignments.append(assignment)

        # Previous suggestions that are no longer selected
        # remain in history but change their status.
        for record in previous_records:

            if (
                record.status == "suggested"
                and record.mentor_id not in selected_mentor_ids
            ):

                record.status = "not_selected"

        # Persist all recommendations together
        db.commit()

        for assignment in saved_assignments:
            db.refresh(assignment)

    except IntegrityError:

        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Database constraint conflict while creating recommendations."
        )

    # Retrieve full records with mentor details
    final_records = (
        db.query(models.Assignment)
        .filter(
            models.Assignment.id.in_([
                assignment.id
                for assignment in saved_assignments
            ])
        )
        .all()
    ) if saved_assignments else []

    final_by_id = {
        record.id: record
        for record in final_records
    }

    ordered_results = [

        serialize_assignment(
            final_by_id[assignment.id]
        )

        for assignment in saved_assignments

    ]

    return {

        "message": "Mentor recommendations generated successfully.",

        "application_id": application.id,

        "student_name": application.student.student_name,

        "recommendations_generated": len(ordered_results),

        "recommendations": ordered_results

    }


# ==========================================
# 3. GET: VIEW ASSIGNMENT RECORDS
# ==========================================

@router.get("/")
def get_assignments(
    application_id: int | None = Query(
        default=None,
        gt=0
    ),

    assignment_status: str | None = Query(
        default=None,
        alias="status"
    ),

    db: Session = Depends(get_db)
):

    query = db.query(
        models.Assignment
    )

    if application_id is not None:

        query = query.filter(
            models.Assignment.application_id == application_id
        )

    if assignment_status:

        query = query.filter(
            models.Assignment.status == assignment_status
        )

    records = query.order_by(
        models.Assignment.total_score.desc()
    ).all()

    return [

        serialize_assignment(record)

        for record in records

    ]
