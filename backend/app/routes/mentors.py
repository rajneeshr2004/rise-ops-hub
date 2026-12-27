
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app import models, schemas
from app.database import get_db


router = APIRouter(
    prefix="/api/mentors",
    tags=["Mentors"]
)


# ==========================================
# POST: REGISTER A NEW MENTOR
# ==========================================

@router.post(
    "/",
    response_model=schemas.MentorResponse,
    status_code=status.HTTP_201_CREATED
)
def create_mentor(
    mentor_data: schemas.MentorCreate,
    db: Session = Depends(get_db)
):

    # Check whether the mentor email already exists
    existing_mentor = db.query(
        models.Mentor
    ).filter(
        models.Mentor.email == mentor_data.email
    ).first()

    if existing_mentor:

        raise HTTPException(
            status_code=409,
            detail="A mentor with this email already exists."
        )

    expertise = mentor_data.expertise.strip()

    if not expertise:

        raise HTTPException(
            status_code=422,
            detail="Mentor expertise cannot be empty."
        )

    new_mentor = models.Mentor(
        name=mentor_data.name.strip(),
        email=mentor_data.email,
        expertise=expertise,
        timezone=mentor_data.timezone,
        max_students=mentor_data.max_students,
        is_available=mentor_data.is_available,
        is_active=mentor_data.is_active
    )

    try:

        db.add(new_mentor)
        db.commit()
        db.refresh(new_mentor)

        return new_mentor

    except IntegrityError:

        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Mentor already exists or database constraint conflict."
        )


# ==========================================
# GET: RETRIEVE ALL MENTORS
# ==========================================

@router.get(
    "/",
    response_model=list[schemas.MentorResponse]
)
def get_mentors(
    db: Session = Depends(get_db)
):

    mentors = db.query(
        models.Mentor
    ).order_by(
        models.Mentor.name.asc()
    ).all()

    return mentors


# ==========================================
# GET: RETRIEVE ONE MENTOR
# ==========================================

@router.get(
    "/{mentor_id}",
    response_model=schemas.MentorResponse
)
def get_mentor(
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

    return mentor


# ==========================================
# PATCH: UPDATE MENTOR PROFILE
# ==========================================

@router.patch(
    "/{mentor_id}",
    response_model=schemas.MentorResponse
)
def update_mentor(
    mentor_id: int,
    update_data: schemas.MentorUpdate,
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

    updates = update_data.model_dump(
        exclude_unset=True,
        exclude_none=True
    )

    if not updates:

        raise HTTPException(
            status_code=422,
            detail="No valid fields provided for update."
        )

    if "expertise" in updates:

        updates["expertise"] = updates["expertise"].strip()

        if not updates["expertise"]:

            raise HTTPException(
                status_code=422,
                detail="Mentor expertise cannot be empty."
            )

    if "name" in updates:
        updates["name"] = updates["name"].strip()

    for field, value in updates.items():

        setattr(mentor, field, value)

    try:

        db.commit()
        db.refresh(mentor)

        return mentor

    except IntegrityError:

        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Unable to update mentor profile."
        )
