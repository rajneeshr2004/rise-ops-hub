
import json
import sqlite3

from pathlib import Path


# ==========================================
# DATABASE LOCATION
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

DATABASE_PATH = PROJECT_ROOT / "data" / "rise_ops.db"


# ==========================================
# NEW DATABASE COLUMNS
# ==========================================

MIGRATIONS = {

    "applications": {

        "subject_area": "VARCHAR(100)",

        "subfield": "VARCHAR(150)",

        "proposed_topic": "TEXT",

        "methodology_preferences": "JSON",

        "readiness_level": "VARCHAR(20)",

        "student_skills": "JSON",

        "preferred_utc_slots": "JSON",

        "mentoring_style_preferences": "JSON"
    },

    "mentors": {

        "subject_areas": "JSON",

        "subfields": "JSON",

        "methodology_expertise": "JSON",

        "supported_readiness_levels": "JSON",

        "available_utc_slots": "JSON",

        "mentoring_styles": "JSON"
    }
}


# ==========================================
# JSON COLUMNS
# ==========================================

JSON_COLUMNS = [

    ("applications", "methodology_preferences"),
    ("applications", "student_skills"),
    ("applications", "preferred_utc_slots"),
    ("applications", "mentoring_style_preferences"),

    ("mentors", "subject_areas"),
    ("mentors", "subfields"),
    ("mentors", "methodology_expertise"),
    ("mentors", "supported_readiness_levels"),
    ("mentors", "available_utc_slots"),
    ("mentors", "mentoring_styles")
]


# ==========================================
# MIGRATION FUNCTION
# ==========================================

def migrate_database():

    if not DATABASE_PATH.exists():

        raise FileNotFoundError(
            f"Database not found: {DATABASE_PATH}"
        )

    columns_added = 0

    with sqlite3.connect(DATABASE_PATH) as connection:

        for table_name, new_columns in MIGRATIONS.items():

            # Verify that the existing table is present
            table_exists = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table'
                AND name = ?
                """,
                (table_name,)
            ).fetchone()

            if table_exists is None:

                raise RuntimeError(
                    f"Required table not found: {table_name}"
                )

            # Read existing table columns
            existing_columns = {

                row[1]

                for row in connection.execute(
                    f'PRAGMA table_info("{table_name}")'
                ).fetchall()

            }

            # Add only missing columns
            for column_name, column_type in new_columns.items():

                if column_name not in existing_columns:

                    connection.execute(
                        f'ALTER TABLE "{table_name}" '
                        f'ADD COLUMN "{column_name}" {column_type}'
                    )

                    columns_added += 1

                    print(
                        f"Added {table_name}.{column_name}"
                    )

                else:

                    print(
                        f"Already exists: {table_name}.{column_name}"
                    )

        # Initialise previously existing records
        # with empty JSON arrays where appropriate
        for table_name, column_name in JSON_COLUMNS:

            connection.execute(
                f"""
                UPDATE "{table_name}"
                SET "{column_name}" = '[]'
                WHERE "{column_name}" IS NULL
                """
            )

        # Backfill structured mentor subject areas
        # from their previously stored expertise strings
        mentor_records = connection.execute(
            """
            SELECT id, expertise, subject_areas
            FROM mentors
            """
        ).fetchall()

        for mentor_id, expertise, subject_areas in mentor_records:

            if not subject_areas or subject_areas == "[]":

                tags = [

                    item.strip()

                    for item in (expertise or "").split(",")

                    if item.strip()

                ]

                connection.execute(
                    """
                    UPDATE mentors
                    SET subject_areas = ?
                    WHERE id = ?
                    """,
                    (
                        json.dumps(tags),
                        mentor_id
                    )
                )

        # Commit all schema and data changes
        connection.commit()

    print("\n--------------------------------")
    print("MATCHING PROFILE MIGRATION DONE")
    print("--------------------------------")

    print(f"New columns added: {columns_added}")

    print("Existing leads preserved.")
    print("Existing students preserved.")
    print("Existing applications preserved.")
    print("Existing mentor profiles preserved.")

    print("Old mentor expertise converted to structured tags.")
    print("JSON fields initialised.")

    print("\nMigration completed successfully!")


if __name__ == "__main__":

    migrate_database()
