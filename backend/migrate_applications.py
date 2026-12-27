
import sqlite3
from pathlib import Path


# Locate our existing SQLite database
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATABASE_PATH = PROJECT_ROOT / "data" / "rise_ops.db"


def migrate_database():

    if not DATABASE_PATH.exists():
        raise FileNotFoundError(
            f"Database not found: {DATABASE_PATH}"
        )

    with sqlite3.connect(DATABASE_PATH) as connection:

        # Check that our applications table exists
        table = connection.execute(
            """
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
            AND name = 'applications'
            """
        ).fetchone()

        if table is None:
            raise RuntimeError(
                "Applications table does not exist."
            )

        before = connection.execute(
            "SELECT COUNT(*) FROM applications"
        ).fetchone()[0]

        # Keep the oldest application for each student
        # and normalized research interest.
        connection.execute(
            """
            DELETE FROM applications
            WHERE id NOT IN (
                SELECT MIN(id)
                FROM applications
                GROUP BY
                    student_id,
                    LOWER(TRIM(research_interest))
            )
            """
        )

        after = connection.execute(
            "SELECT COUNT(*) FROM applications"
        ).fetchone()[0]

        # Add a unique database index.
        # This also protects against case and whitespace variations.
        connection.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS
            uq_application_student_interest
            ON applications (
                student_id,
                LOWER(TRIM(research_interest))
            )
            """
        )

        connection.commit()

    print("Database migration successful!")
    print(f"Applications before cleanup: {before}")
    print(f"Duplicate records removed: {before - after}")
    print(f"Applications remaining: {after}")
    print("Unique application index created.")


if __name__ == "__main__":
    migrate_database()
