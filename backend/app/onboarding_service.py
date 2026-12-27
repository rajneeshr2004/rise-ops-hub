
from sqlalchemy.orm import Session

from app import models


# ==========================================
# DEFAULT ONBOARDING TASK TEMPLATES
# ==========================================

DEFAULT_ONBOARDING_TASKS = [

    {
        "task_key": "profile_completion",

        "title": "Complete Student Profile",

        "description": (
            "Verify student details, academic background, "
            "contact information and research interests."
        ),

        "is_required": True
    },

    {
        "task_key": "guardian_consent",

        "title": "Parent / Guardian Consent",

        "description": (
            "Obtain and record the required parent or "
            "guardian consent documentation."
        ),

        "is_required": True
    },

    {
        "task_key": "research_orientation",

        "title": "Complete Research Orientation",

        "description": (
            "Introduce the student to the research process, "
            "project expectations and academic responsibilities."
        ),

        "is_required": True
    },

    {
        "task_key": "mentor_intro_session",

        "title": "Schedule Mentor Introduction",

        "description": (
            "Coordinate the introductory meeting between "
            "the student and confirmed mentor."
        ),

        "is_required": True
    },

    {
        "task_key": "program_guidelines",

        "title": "Acknowledge Programme Guidelines",

        "description": (
            "Confirm that the student and guardian "
            "have reviewed the programme guidelines."
        ),

        "is_required": True
    }

]


# ==========================================
# GENERATE ONBOARDING TASKS
# ==========================================

def ensure_onboarding_tasks(
    db: Session,
    enrollment_id: int
) -> int:

    # Retrieve existing task keys
    existing_tasks = db.query(
        models.OnboardingTask.task_key
    ).filter(
        models.OnboardingTask.enrollment_id == enrollment_id
    ).all()

    existing_keys = {
        item[0]
        for item in existing_tasks
    }

    created_count = 0

    # Create only missing tasks
    for template in DEFAULT_ONBOARDING_TASKS:

        if template["task_key"] in existing_keys:
            continue

        task = models.OnboardingTask(

            enrollment_id=enrollment_id,

            task_key=template["task_key"],

            title=template["title"],

            description=template["description"],

            status="pending",

            is_required=template["is_required"]

        )

        db.add(task)

        created_count += 1

    # The caller is responsible for committing.
    # This allows payment and task creation to
    # participate in the same database transaction.

    return created_count
