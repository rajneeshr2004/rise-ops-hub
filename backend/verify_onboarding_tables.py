
import sqlite3

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]

DATABASE_PATH = PROJECT_ROOT / "data" / "rise_ops.db"


EXPECTED_TABLES = [
    "enrollments",
    "payments",
    "payment_webhook_events",
    "onboarding_tasks"
]


def verify_database():

    print("\n========== ONBOARDING DATABASE CHECK ==========\n")

    if not DATABASE_PATH.exists():

        raise FileNotFoundError(
            f"Database not found: {DATABASE_PATH}"
        )

    with sqlite3.connect(DATABASE_PATH) as connection:

        for table in EXPECTED_TABLES:

            result = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = ?
                AND name = ?
                """,
                ("table", table)
            ).fetchone()

            if result:

                print(f"[FOUND] {table}")

                columns = connection.execute(
                    f'PRAGMA table_info("{table}")'
                ).fetchall()

                print(f"Columns: {len(columns)}")

            else:

                print(f"[MISSING] {table}")

        print("\nEXISTING BUSINESS RECORDS:")

        for table in [
            "mentors",
            "applications",
            "assignments"
        ]:

            count = connection.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0]

            print(f"{table}: {count}")

    print("\n========== CHECK COMPLETE ==========\n")


if __name__ == "__main__":

    verify_database()
