
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status
)

from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from app import models, schemas
from app.database import get_db

from app.matching_taxonomy import TAXONOMY


router = APIRouter(
    tags=["Matching Profiles"]
)


# ==========================================
# 1. GET STANDARD RESEARCH TAXONOMY
# ==========================================

@router.get(
    "/api/matching/taxonomy",
    tags=["Matching Profiles"]
)
def get_matching_taxonomy():

    return TAXONOMY


# ==========================================
# 2. UPDATE STUDENT RESEARCH PROFILE
# ==========================================

@router.patch(
    "/api/applications/{application_id}/matching-profile",
    response_model=schemas.ApplicationResponse
)
def update_application_matching_profile(
    application_id: int,
    profile_data: schemas.ApplicationMatchingProfileUpdate,
    db: Session = Depends(get_db)
):

    # Find the application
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

    # Rejected applications cannot be modified for matching
    if application.status == "rejected":

        raise HTTPException(
            status_code=409,
            detail="Rejected applications cannot receive matching profile updates."
        )

    # Extract only the fields provided by the administrator
    updates = profile_data.model_dump(
        exclude_unset=True,
        exclude_none=True
    )

    if not updates:

        raise HTTPException(
            status_code=422,
            detail="No matching profile fields provided."
        )

    # Apply changes
    for field, value in updates.items():

        setattr(
            application,
            field,
            value
        )

    # Record the modification
    audit_entry = models.AuditLog(

        entity_type="application",

        entity_id=application.id,

        action="matching_profile_updated",

        old_value="previous_profile",

        new_value="updated_profile",

        actor="demo_admin",

        notes=(
            "Updated matching profile fields: "
            + ", ".join(sorted(updates.keys()))
        )
    )

    try:

        db.add(audit_entry)

        db.commit()

        db.refresh(application)

        return application

    except SQLAlchemyError:

        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Unable to update application matching profile."
        )


# ==========================================
# 3. UPDATE MENTOR MATCHING PROFILE
# ==========================================

@router.patch(
    "/api/mentors/{mentor_id}/matching-profile",
    response_model=schemas.MentorResponse
)
def update_mentor_matching_profile(
    mentor_id: int,
    profile_data: schemas.MentorMatchingProfileUpdate,
    db: Session = Depends(get_db)
):

    # Find mentor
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

    # Extract provided fields
    updates = profile_data.model_dump(
        exclude_unset=True,
        exclude_none=True
    )

    if not updates:

        raise HTTPException(
            status_code=422,
            detail="No matching profile fields provided."
        )

    # Update mentor profile
    for field, value in updates.items():

        setattr(
            mentor,
            field,
            value
        )

    # Add audit history
    audit_entry = models.AuditLog(

        entity_type="mentor",

        entity_id=mentor.id,

        action="matching_profile_updated",

        old_value="previous_profile",

        new_value="updated_profile",

        actor="demo_admin",

        notes=(
            "Updated matching profile fields: "
            + ", ".join(sorted(updates.keys()))
        )
    )

    try:

        db.add(audit_entry)

        db.commit()

        db.refresh(mentor)

        return mentor

    except SQLAlchemyError:

        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Unable to update mentor matching profile."
        )
