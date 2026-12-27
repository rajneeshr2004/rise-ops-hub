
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
from app.payment_schemas import EnrollmentResponse


router = APIRouter(
    prefix="/api/enrollments",
    tags=["Student Enrollment"]
)


# ==========================================
# 1. CREATE ENROLLMENT FROM CONFIRMED ASSIGNMENT
# ==========================================

@router.post(
    "/from-assignment/{assignment_id}",
    response_model=EnrollmentResponse,
    status_code=201
)
def create_enrollment(
    assignment_id: int,
    response: Response,
    db: Session = Depends(get_db)
):

    # Find assignment
    assignment = db.query(
        models.Assignment
    ).filter(
        models.Assignment.id == assignment_id
    ).first()

    if not assignment:

        raise HTTPException(
            status_code=404,
            detail="Mentor assignment not found."
        )

    # Only confirmed assignments can be enrolled
    if assignment.status != "confirmed":

        raise HTTPException(
            status_code=409,
            detail="Enrollment requires a confirmed mentor assignment."
        )

    # Check existing enrollment
    existing_enrollment = db.query(
        models.Enrollment
    ).filter(
        models.Enrollment.assignment_id == assignment.id
    ).first()

    # Idempotency: return existing enrollment
    # instead of creating another one.
    if existing_enrollment:

        response.status_code = 200

        return existing_enrollment

    # Retrieve application
    application = db.query(
        models.Application
    ).filter(
        models.Application.id == assignment.application_id
    ).first()

    if not application:

        raise HTTPException(
            status_code=404,
            detail="Associated application not found."
        )

    try:

        new_enrollment = models.Enrollment(

            assignment_id=assignment.id,

            application_id=application.id,

            student_id=application.student_id,

            status="payment_pending"

        )

        db.add(new_enrollment)

        db.commit()

        db.refresh(new_enrollment)

        return new_enrollment

    except IntegrityError:

        db.rollback()

        # Recover gracefully if another request
        # created the same enrollment concurrently.
        existing_enrollment = db.query(
            models.Enrollment
        ).filter(
            models.Enrollment.assignment_id == assignment.id
        ).first()

        if existing_enrollment:

            response.status_code = 200

            return existing_enrollment

        raise HTTPException(
            status_code=409,
            detail="Unable to create enrollment due to a database conflict."
        )


# ==========================================
# 2. GET ALL ENROLLMENTS
# ==========================================

@router.get(
    "/",
    response_model=list[EnrollmentResponse]
)
def get_enrollments(
    db: Session = Depends(get_db)
):

    return db.query(
        models.Enrollment
    ).order_by(
        models.Enrollment.created_at.desc()
    ).all()


# ==========================================
# 3. GET ONE ENROLLMENT
# ==========================================

@router.get(
    "/{enrollment_id}",
    response_model=EnrollmentResponse
)
def get_enrollment(
    enrollment_id: int,
    db: Session = Depends(get_db)
):

    enrollment = db.query(
        models.Enrollment
    ).filter(
        models.Enrollment.id == enrollment_id
    ).first()

    if not enrollment:

        raise HTTPException(
            status_code=404,
            detail="Enrollment not found."
        )

    return enrollment
