
# ==========================================
# STANDARD RESEARCH TAXONOMY
# ==========================================

SUBJECT_AREAS = {
    "computer_science",
    "data_science",
    "environmental_science",
    "biology",
    "medicine",
    "engineering",
    "physics",
    "chemistry",
    "mathematics",
    "economics",
    "business",
    "political_science",
    "law",
    "psychology",
    "sociology",
    "history",
    "literature",
    "public_policy",
    "humanities"
}


SUBFIELDS = {
    "climate_science",
    "climate_data_science",
    "sustainability",
    "environmental_policy",
    "machine_learning",
    "artificial_intelligence",
    "deep_learning",
    "health_informatics",
    "biomedical_research",
    "public_health",
    "statistics",
    "data_analytics",
    "computational_biology",
    "renewable_energy",
    "econometrics",
    "behavioural_science",
    "ai_ethics",
    "computational_politics",
    "quantum_materials",
    "materials_science",
    "research_methods",
    "business_analytics",
    "finance",
    "marketing",
    "social_science"
}


METHODOLOGIES = {
    "quantitative",
    "qualitative",
    "mixed_methods",
    "systematic_literature_review",
    "computational_modelling",
    "statistical_modelling",
    "machine_learning",
    "experimental_design",
    "case_study",
    "survey_research",
    "interview_based",
    "archival_research",
    "comparative_analysis",
    "theoretical_analysis",
    "field_research",
    "laboratory_research",
    "content_analysis"
}


STUDENT_SKILLS = {
    "python",
    "r",
    "sql",
    "statistics",
    "data_analysis",
    "literature_review",
    "academic_writing",
    "experimental_design",
    "interviewing",
    "survey_design",
    "programming",
    "mathematics",
    "critical_thinking",
    "research_synthesis",
    "data_visualisation",
    "scientific_writing",
    "spreadsheet_analysis"
}


READINESS_LEVELS = {
    "beginner",
    "intermediate",
    "advanced"
}


MENTORING_STYLES = {
    "structured_guidance",
    "hands_on",
    "socratic_questioning",
    "independent_research",
    "frequent_feedback",
    "discussion_based",
    "milestone_driven"
}


# Standardised UTC availability windows.
# Each window represents a four-hour period.

DAYS = [
    "mon", "tue", "wed", "thu",
    "fri", "sat", "sun"
]

TIME_WINDOWS = [
    ("00", "04"),
    ("04", "08"),
    ("08", "12"),
    ("12", "16"),
    ("16", "20"),
    ("20", "24")
]


UTC_TIME_SLOTS = {

    f"{day}_{start}_{end}_utc"

    for day in DAYS

    for start, end in TIME_WINDOWS

}


# ==========================================
# VALIDATION HELPERS
# ==========================================

def normalise_choice(
    value: str,
    allowed_values: set[str],
    field_name: str
) -> str:

    cleaned = (
        value.strip()
        .lower()
        .replace("-", "_")
        .replace(" ", "_")
    )

    if cleaned not in allowed_values:

        raise ValueError(
            f"Invalid {field_name}: '{value}'. "
            f"Allowed values: {sorted(allowed_values)}"
        )

    return cleaned


def normalise_tags(
    values: list[str],
    allowed_values: set[str],
    field_name: str
) -> list[str]:

    if not isinstance(values, list):
        raise ValueError(
            f"{field_name} must be a list."
        )

    cleaned_values = []

    for value in values:

        cleaned = normalise_choice(
            value,
            allowed_values,
            field_name
        )

        if cleaned not in cleaned_values:
            cleaned_values.append(cleaned)

    return cleaned_values


# ==========================================
# TAXONOMY RESPONSE FOR FRONTEND
# ==========================================

TAXONOMY = {

    "subject_areas": sorted(SUBJECT_AREAS),

    "subfields": sorted(SUBFIELDS),

    "methodologies": sorted(METHODOLOGIES),

    "student_skills": sorted(STUDENT_SKILLS),

    "readiness_levels": sorted(READINESS_LEVELS),

    "mentoring_styles": sorted(MENTORING_STYLES),

    "utc_time_slots": sorted(UTC_TIME_SLOTS)
}
