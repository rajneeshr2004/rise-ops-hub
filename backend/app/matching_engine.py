
from app import models


# ==========================================
# MATCHING METHODOLOGY CONFIGURATION
# ==========================================

WEIGHTS = {
    "subject_area": 15,
    "subfield": 20,
    "methodology": 25,
    "readiness": 15,
    "schedule": 15,
    "mentoring_style": 10
}

assert sum(WEIGHTS.values()) == 100


READINESS_ORDER = {
    "beginner": 1,
    "intermediate": 2,
    "advanced": 3
}


CAPACITY_STATUSES = {
    "proposed",
    "confirmed"
}


# ==========================================
# 1. STUDENT PROFILE VALIDATION
# ==========================================

def validate_application_profile(application):

    missing_fields = []

    if not application.subject_area:
        missing_fields.append("subject_area")

    if not application.subfield:
        missing_fields.append("subfield")

    if not application.methodology_preferences:
        missing_fields.append("methodology_preferences")

    if not application.readiness_level:
        missing_fields.append("readiness_level")

    if not application.preferred_utc_slots:
        missing_fields.append("preferred_utc_slots")

    if not application.mentoring_style_preferences:
        missing_fields.append("mentoring_style_preferences")

    return missing_fields


# ==========================================
# 2. MENTOR ELIGIBILITY ASSESSMENT
# ==========================================

def assess_mentor(
    application,
    mentor,
    active_assignment_count
):

    reasons = []

    # --------------------------------------
    # A. Check mentor activity and availability
    # --------------------------------------

    if not mentor.is_active:

        reasons.append(
            "Mentor is inactive."
        )

    if not mentor.is_available:

        reasons.append(
            "Mentor is currently unavailable."
        )

    # --------------------------------------
    # B. Check remaining capacity
    # --------------------------------------

    remaining_capacity = (
        mentor.max_students - active_assignment_count
    )

    if remaining_capacity <= 0:

        reasons.append(
            "Mentor has reached maximum capacity."
        )

    # --------------------------------------
    # C. Check mentor profile completeness
    # --------------------------------------

    required_fields = {

        "subject_areas": mentor.subject_areas,

        "subfields": mentor.subfields,

        "methodology_expertise": mentor.methodology_expertise,

        "supported_readiness_levels": (
            mentor.supported_readiness_levels
        ),

        "available_utc_slots": mentor.available_utc_slots,

        "mentoring_styles": mentor.mentoring_styles

    }

    for field, value in required_fields.items():

        if not value:

            reasons.append(
                f"Mentor profile missing: {field}."
            )

    # --------------------------------------
    # D. HARD FILTER: ACADEMIC ALIGNMENT
    # --------------------------------------

    subject_area_match = (
        application.subject_area
        in (mentor.subject_areas or [])
    )

    subfield_match = (
        application.subfield
        in (mentor.subfields or [])
    )

    academic_alignment = {

        "subject_area_match": subject_area_match,

        "subfield_match": subfield_match,

        "academic_alignment_satisfied": (
            subject_area_match or subfield_match
        )

    }

    # A dedicated primary research mentor must
    # match at least one academic dimension.
    # Methodology compatibility alone is insufficient.

    if not academic_alignment[
        "academic_alignment_satisfied"
    ]:

        reasons.append(
            "No direct academic subject or subfield "
            "alignment for a primary research mentor."
        )

    # --------------------------------------
    # E. Check overlapping UTC meeting slots
    # --------------------------------------

    student_slots = set(
        application.preferred_utc_slots or []
    )

    mentor_slots = set(
        mentor.available_utc_slots or []
    )

    overlapping_slots = sorted(
        student_slots.intersection(mentor_slots)
    )

    if not overlapping_slots:

        reasons.append(
            "No overlapping preferred meeting slots."
        )

    # --------------------------------------
    # FINAL ELIGIBILITY DECISION
    # --------------------------------------

    if reasons:

        return {

            "eligible": False,

            "eligibility_reasons": reasons,

            "academic_alignment": academic_alignment,

            "remaining_capacity": max(
                0,
                remaining_capacity
            ),

            "overlapping_utc_slots": overlapping_slots

        }

    # ======================================
    # ELIGIBLE MENTOR: CALCULATE SCORES
    # ======================================

    # --------------------------------------
    # 1. SUBJECT AND SUBFIELD: 35 POINTS
    # --------------------------------------

    subject_area_score = (
        WEIGHTS["subject_area"]
        if subject_area_match
        else 0
    )

    subfield_score = (
        WEIGHTS["subfield"]
        if subfield_match
        else 0
    )

    subject_score = (
        subject_area_score + subfield_score
    )

    # --------------------------------------
    # 2. METHODOLOGY: 25 POINTS
    # --------------------------------------

    student_methods = set(
        application.methodology_preferences
    )

    mentor_methods = set(
        mentor.methodology_expertise
    )

    matched_methods = sorted(
        student_methods.intersection(mentor_methods)
    )

    methodology_score = round(
        WEIGHTS["methodology"]
        * len(matched_methods)
        / len(student_methods),
        2
    )

    # --------------------------------------
    # 3. READINESS: 15 POINTS
    # --------------------------------------

    student_readiness = application.readiness_level

    supported_levels = set(
        mentor.supported_readiness_levels
    )

    readiness_score = 0

    if student_readiness in supported_levels:

        readiness_score = WEIGHTS["readiness"]

        readiness_explanation = (
            "Exact academic readiness level supported."
        )

    else:

        student_level = READINESS_ORDER.get(
            student_readiness
        )

        adjacent_supported = any(

            abs(
                READINESS_ORDER.get(level, -100)
                - student_level
            ) == 1

            for level in supported_levels

        )

        if adjacent_supported:

            readiness_score = round(
                WEIGHTS["readiness"] / 2,
                2
            )

            readiness_explanation = (
                "Adjacent academic readiness level supported."
            )

        else:

            readiness_explanation = (
                "Academic readiness level not directly supported."
            )

    # --------------------------------------
    # 4. SCHEDULE: 15 POINTS
    # --------------------------------------

    schedule_score = round(
        WEIGHTS["schedule"]
        * len(overlapping_slots)
        / len(student_slots),
        2
    )

    # --------------------------------------
    # 5. MENTORING STYLE: 10 POINTS
    # --------------------------------------

    student_styles = set(
        application.mentoring_style_preferences
    )

    mentor_styles = set(
        mentor.mentoring_styles
    )

    matched_styles = sorted(
        student_styles.intersection(mentor_styles)
    )

    style_score = round(
        WEIGHTS["mentoring_style"]
        * len(matched_styles)
        / len(student_styles),
        2
    )

    # --------------------------------------
    # TOTAL SCORE
    # --------------------------------------

    total_score = round(
        subject_score
        + methodology_score
        + readiness_score
        + schedule_score
        + style_score,
        2
    )

    # --------------------------------------
    # EXPLAINABLE MATCH RESULT
    # --------------------------------------

    explanation = {

        "academic_alignment": academic_alignment,

        "subject_area": {

            "student": application.subject_area,

            "mentor_areas": mentor.subject_areas,

            "points": subject_area_score,

            "maximum": WEIGHTS["subject_area"]

        },

        "subfield": {

            "student": application.subfield,

            "mentor_subfields": mentor.subfields,

            "points": subfield_score,

            "maximum": WEIGHTS["subfield"]

        },

        "methodology": {

            "student_preferences": sorted(student_methods),

            "mentor_expertise": sorted(mentor_methods),

            "matched": matched_methods,

            "points": methodology_score,

            "maximum": WEIGHTS["methodology"]

        },

        "readiness": {

            "student_level": student_readiness,

            "mentor_supported_levels": sorted(supported_levels),

            "assessment": readiness_explanation,

            "points": readiness_score,

            "maximum": WEIGHTS["readiness"]

        },

        "schedule": {

            "student_slots": sorted(student_slots),

            "mentor_slots": sorted(mentor_slots),

            "overlapping_slots": overlapping_slots,

            "points": schedule_score,

            "maximum": WEIGHTS["schedule"]

        },

        "mentoring_style": {

            "student_preferences": sorted(student_styles),

            "mentor_styles": sorted(mentor_styles),

            "matched": matched_styles,

            "points": style_score,

            "maximum": WEIGHTS["mentoring_style"]

        },

        "capacity": {

            "maximum_students": mentor.max_students,

            "active_assignments": active_assignment_count,

            "remaining_capacity": remaining_capacity

        },

        "total_score": total_score

    }

    return {

        "eligible": True,

        "eligibility_reasons": [],

        "academic_alignment": academic_alignment,

        "remaining_capacity": remaining_capacity,

        "overlapping_utc_slots": overlapping_slots,

        "subject_score": subject_score,

        "methodology_score": methodology_score,

        "readiness_score": readiness_score,

        "schedule_score": schedule_score,

        "mentoring_style_score": style_score,

        "total_score": total_score,

        "match_explanation": explanation

    }
