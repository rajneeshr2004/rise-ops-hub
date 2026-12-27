import sqlite3
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATABASE_PATH = PROJECT_ROOT / "data" / "rise_ops.db"

print("\n========== DATABASE VERIFICATION ==========\n")

if not DATABASE_PATH.exists():
    print("ERROR: Database file not found!")
    raise SystemExit(1)

print("Database:", DATABASE_PATH)

with sqlite3.connect(DATABASE_PATH) as connection:

    tables = [
        row[0]
        for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
    ]

    print("\nEXISTING TABLES:")
    for table in tables:
        print("-", table)

    if "assignments" not in tables:
        print("\nERROR: Assignments table does not exist yet.")
    else:
        columns = [
            row[1]
            for row in connection.execute(
                "PRAGMA table_info(assignments)"
            ).fetchall()
        ]

        print("\nASSIGNMENTS TABLE:")
        print("Columns:", len(columns))

        for column in columns:
            print("-", column)

    print("\nEXISTING RECORD COUNTS:")

    for table in ["mentors", "applications", "assignments"]:

        if table in tables:
            count = connection.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0]

            print(f"{table}: {count}")

    if "assignments" in tables:

        indexes = connection.execute(
            "PRAGMA index_list(assignments)"
        ).fetchall()

        print("\nASSIGNMENT INDEXES:")
        for index in indexes:
            print("-", index[1])

print("\n========== VERIFICATION COMPLETE ==========\n")
