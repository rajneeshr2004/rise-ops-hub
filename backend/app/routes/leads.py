
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app import models, schemas
from app.database import get_db


router = APIRouter(
    prefix="/api/leads",
    tags=["Leads"]
)


# Create a new lead
@router.post(
    "/",
    response_model=schemas.LeadResponse,
    status_code=status.HTTP_201_CREATED
)
def create_lead(
    lead_data: schemas.LeadCreate,
    db: Session = Depends(get_db)
):

    # Check whether the same parent has already
    # submitted an enquiry for this student
    existing_lead = db.query(models.Lead).filter(
        models.Lead.email == lead_data.email,
        models.Lead.student_name == lead_data.student_name
    ).first()

    if existing_lead:
        raise HTTPException(
            status_code=409,
            detail="This enquiry already exists."
        )

    new_lead = models.Lead(**lead_data.model_dump())

    db.add(new_lead)
    db.commit()
    db.refresh(new_lead)

    return new_lead


# View all leads
@router.get(
    "/",
    response_model=list[schemas.LeadResponse]
)
def get_leads(db: Session = Depends(get_db)):

    leads = db.query(models.Lead).order_by(
        models.Lead.created_at.desc()
    ).all()

    return leads
