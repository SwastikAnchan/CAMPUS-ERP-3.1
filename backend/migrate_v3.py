"""Upgrade an Exams database without replacing existing records or tables."""

import argparse
from sqlalchemy import inspect
from app.db.database import engine, Base
from app.models import services, exams, nmam_cse, all_models
from migrate_exams import backup


def upgrade(target, apply=False):
    tables = [
        mapper.local_table
        for mapper in Base.registry.mappers
        if mapper.class_.__module__ == services.__name__
    ]
    inspector = inspect(target)
    existing = set(inspector.get_table_names())
    required = {
        "users",
        "students",
        "faculty",
        "timetable_slots",
        "exam_scores",
        "exam_releases",
        "semesters",
        "write_locks",
    }
    if not required.issubset(existing):
        raise SystemExit(
            "Select the existing CampusERP Exams database. For a fresh database use python -m app.db.init_db."
        )
    pending = [table for table in tables if table.name not in existing]
    print("Database", target.url.database)
    print("New tables", ", ".join(sorted(t.name for t in pending)) or "none")
    if pending and apply:
        if target is not engine:
            raise ValueError("Use configured database for backup")
        backup()
        Base.metadata.create_all(target, tables=pending, checkfirst=True)
        print("CampusERP 3.0 tables created. Existing records retained.")
    return len(pending)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--apply", action="store_true", help="Back up and add missing tables"
    )
    args = parser.parse_args()
    upgrade(engine, args.apply)
