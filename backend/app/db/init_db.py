"""Create the supported schema on a new MySQL or explicit SQLite database."""
from sqlalchemy import inspect, select
from sqlalchemy.exc import IntegrityError

from app.db.database import Base, engine
from app.models.all_models import WriteLock
import app.models.nmam_cse  # Register the optional CSE catalog tables.
import app.models.services
import app.models.academic


def init_db(target=engine):
    inspector = inspect(target)
    if target.dialect.name == "mysql" and inspector.has_table("marks"):
        assessment = next(c for c in inspector.get_columns("marks") if c["name"] == "assessment_type")
        if "MSE1" not in getattr(assessment["type"], "enums", ()):
            raise RuntimeError("Run python migrate_academics.py, review the output, then run it with --apply before starting CampusERP.")
    if inspector.has_table("campus_sessions") and not inspector.has_table("lab_rooms"):
        raise RuntimeError("Back up the CampusERP 3.0 database and run python migrate_31.py --apply before startup.")
    if inspector.has_table("users") and "failed_logins" not in {c["name"] for c in inspector.get_columns("users")}:
        raise RuntimeError("Use migrate_sqlite.py with the old database and a new MySQL database.")
    from sqlalchemy.orm import Session
    from app.core.exams import upgrade
    if inspector.has_table("subjects"):
        names = {col["name"] for col in inspector.get_columns("subjects")}
        with target.begin() as conn:
            if "course_type" not in names:
                conn.exec_driver_sql("ALTER TABLE subjects ADD COLUMN course_type VARCHAR(20) NOT NULL DEFAULT 'THEORY'")
            if "formula" not in names:
                conn.exec_driver_sql("ALTER TABLE subjects ADD COLUMN formula JSON")
    Base.metadata.create_all(target)
    with Session(target) as db:
        upgrade(db)
        db.commit()
    with target.begin() as connection:
        for name in ("schedule", "accounts"):
            if connection.execute(select(WriteLock.name).where(WriteLock.name == name)).scalar() is None:
                try:
                    with connection.begin_nested():
                        connection.execute(WriteLock.__table__.insert().values(name=name, revision=0))
                except IntegrityError:
                    pass


if __name__ == "__main__":
    init_db()
