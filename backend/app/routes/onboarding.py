
from datetime import datetime

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Response
)

from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from app import models

from app.database import get_db

from app.onboarding_service import (
    ensure_onboarding_tasks
)

from app.onboarding_schemas import (
    OnboardingTaskResponse,
    OnboardingTaskUpdate
)


router = APIRouter(
    prefix="/api/onboarding",
    tags=["Student Onboarding"]
)


# ==========================================
# ALLOWED TASK STATUS TRANSITIONS
# ==========================================

ALLOWED_TASK_TRANSITIONS = {

    "pending": {
        "in_progress",
        "completed",
        "waived"
    },

    "in_progress": {
        "completed",
        "waived"
    },

    "completed": set(),

    "waived": set()

}


# ==========================================
# 1. GENERATE TASKS FOR AN ACTIVE ENROLLMENT
# ==========================================

@router.post(
    "/enrollments/{enrollment_id}/generate-tasks"
)
def generate_onboarding_tasks(
    enrollment_id: int,
    response: Response,
    db: Session = Depends(get_db)
):

    # Find enrollment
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

    # Enrollment must be active
    if enrollment.status != "active":

        raise HTTPException(
            status_code=409,
            detail="Onboarding requires an active enrollment."
        )

    # Verify that payment has actually succeeded
    paid_payment = db.query(
        models.Payment
    ).filter(
        models.Payment.enrollment_id == enrollment.id,
        models.Payment.status == "paid"
    ).first()

    if not paid_payment:

        raise HTTPException(
            status_code=409,
            detail="A successful payment is required before onboarding."
        )

    try:

        # Generate missing tasks only
        created_count = ensure_onboarding_tasks(
            db,
            enrollment.id
        )

        # Record generation event when new tasks are created
        if created_count > 0:

            audit_entry = models.AuditLog(

                entity_type="enrollment",

                entity_id=enrollment.id,

                action="onboarding_tasks_generated",

                old_value="0",

                new_value=str(created_count),

                actor="system",

                notes=(
                    f"{created_count} onboarding tasks "
                    "generated after payment verification."
                )

            )

            db.add(audit_entry)

        db.commit()

        total_tasks = db.query(
            models.OnboardingTask
        ).filter(
            models.OnboardingTask.enrollment_id == enrollment.id
        ).count()

        # First generation returns 201.
        # Repeated generation returns 200.
        response.status_code = (
            201 if created_count > 0 else 200
        )

        return {

            "message": (
                "Onboarding tasks generated successfully."
                if created_count > 0
                else "Onboarding tasks already exist."
            ),

            "enrollment_id": enrollment.id,

            "tasks_created": created_count,

            "total_tasks": total_tasks

        }

    except SQLAlchemyError:

        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Unable to generate onboarding tasks."
        )


# ==========================================
# 2. GET ALL TASKS FOR AN ENROLLMENT
# ==========================================

@router.get(
    "/enrollments/{enrollment_id}/tasks",
    response_model=list[OnboardingTaskResponse]
)
def get_onboarding_tasks(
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

    tasks = db.query(
        models.OnboardingTask
    ).filter(
        models.OnboardingTask.enrollment_id == enrollment_id
    ).order_by(
        models.OnboardingTask.id.asc()
    ).all()

    return tasks


# ==========================================
# 3. UPDATE AN ONBOARDING TASK
# ==========================================

@router.patch(
    "/tasks/{task_id}",
    response_model=OnboardingTaskResponse
)
def update_onboarding_task(
    task_id: int,
    update_data: OnboardingTaskUpdate,
    db: Session = Depends(get_db)
):

    task = db.query(
        models.OnboardingTask
    ).filter(
        models.OnboardingTask.id == task_id
    ).first()

    if not task:

        raise HTTPException(
            status_code=404,
            detail="Onboarding task not found."
        )

    old_status = task.status

    new_status = update_data.status

    # Validate transition
    allowed_statuses = ALLOWED_TASK_TRANSITIONS.get(
        old_status,
        set()
    )

    if new_status not in allowed_statuses:

        raise HTTPException(
            status_code=409,
            detail=(
                f"Invalid task transition: "
                f"{old_status} -> {new_status}. "
                f"Allowed transitions: "
                f"{sorted(allowed_statuses)}"
            )
        )

    # Waiving a required task needs a reason
    if (
        new_status == "waived"
        and task.is_required
        and not (update_data.notes or "").strip()
    ):

        raise HTTPException(
            status_code=422,
            detail="A reason is required to waive a mandatory task."
        )

    try:

        task.status = new_status

        if new_status == "completed":

            task.completed_by = update_data.actor

            task.completed_at = datetime.utcnow()

        elif new_status == "in_progress":

            task.completed_by = None

            task.completed_at = None

        elif new_status == "waived":

            task.completed_by = None

            task.completed_at = None

        # Create an audit record
        audit_entry = models.AuditLog(

            entity_type="onboarding_task",

            entity_id=task.id,

            action="onboarding_task_status_changed",

            old_value=old_status,

            new_value=new_status,

            actor=update_data.actor,

            notes=update_data.notes

        )

        db.add(audit_entry)

        db.commit()

        db.refresh(task)

        return task

    except SQLAlchemyError:

        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Unable to update onboarding task."
        )


# ==========================================
# 4. GET ONBOARDING PROGRESS SUMMARY
# ==========================================

@router.get(
    "/enrollments/{enrollment_id}/summary"
)
def get_onboarding_summary(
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

    tasks = db.query(
        models.OnboardingTask
    ).filter(
        models.OnboardingTask.enrollment_id == enrollment_id
    ).all()

    total_tasks = len(tasks)

    required_tasks = [
        task
        for task in tasks
        if task.is_required
    ]

    required_total = len(required_tasks)

    completed = sum(
        1
        for task in tasks
        if task.status == "completed"
    )

    pending = sum(
        1
        for task in tasks
        if task.status == "pending"
    )

    in_progress = sum(
        1
        for task in tasks
        if task.status == "in_progress"
    )

    waived = sum(
        1
        for task in tasks
        if task.status == "waived"
    )

    resolved_required = sum(
        1
        for task in required_tasks
        if task.status in {"completed", "waived"}
    )

    completion_percentage = (

        round(
            resolved_required / required_total * 100,
            2
        )

        if required_total > 0

        else 100.0

    )

    if required_total == 0:

        onboarding_status = "not_started"

    elif resolved_required == required_total:

        onboarding_status = "completed"

    elif completed or in_progress or waived:

        onboarding_status = "in_progress"

    else:

        onboarding_status = "not_started"

    return {

        "enrollment_id": enrollment.id,

        "student_id": enrollment.student_id,

        "enrollment_status": enrollment.status,

        "onboarding_status": onboarding_status,

        "total_tasks": total_tasks,

        "required_tasks": required_total,

        "completed_tasks": completed,

        "pending_tasks": pending,

        "in_progress_tasks": in_progress,

        "waived_tasks": waived,

        "completion_percentage": completion_percentage,

        "all_required_tasks_resolved": (
            resolved_required == required_total
            and required_total > 0
        )

    }


# ==========================================
# 5. GET ONBOARDING AUDIT HISTORY
# ==========================================

@router.get(
    "/tasks/{task_id}/history"
)
def get_onboarding_task_history(
    task_id: int,
    db: Session = Depends(get_db)
):

    task = db.query(
        models.OnboardingTask
    ).filter(
        models.OnboardingTask.id == task_id
    ).first()

    if not task:

        raise HTTPException(
            status_code=404,
            detail="Onboarding task not found."
        )

    history = db.query(
        models.AuditLog
    ).filter(
        models.AuditLog.entity_type == "onboarding_task",
        models.AuditLog.entity_id == task_id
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
