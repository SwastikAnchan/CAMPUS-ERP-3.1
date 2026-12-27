"""Non-destructive upgrade of CampusERP 3.0 using Alembic operations."""

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import inspect, MetaData
from app.db.database import Base, engine
from app.models import academic, services, exams, all_models, nmam_cse
from migrate_exams import backup
import argparse


def upgrade(target, apply=False):
    existing = set(inspect(target).get_table_names())
    if (
        not {
            "campus_sessions",
            "campus_offices",
            "exam_scores",
            "attendance",
            "timetable_slots",
        }
        <= existing
    ):
        raise SystemExit(
            "Expected a 3.0 database. Upgrade older installations using migrate_v3.py first."
        )
    names = {
        m.local_table.name
        for m in Base.registry.mappers
        if m.class_.__module__ == academic.__name__
    }
    pending = [t for t in Base.metadata.sorted_tables if t.name in names - existing]
    print(target.url.database, "Missing tables:", [t.name for t in pending])
    if apply and pending:
        if target is not engine:
            raise ValueError("Back up the selected database first")
        backup()
        with target.begin() as conn:
            op = Operations(MigrationContext.configure(conn))
            from alembic.operations.ops import CreateTableOp, CreateIndexOp

            for t in pending:
                op.invoke(CreateTableOp.from_table(t))
                for index in t.indexes:
                    op.invoke(CreateIndexOp.from_index(index))
    return len(pending)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--apply", action="store_true")
    upgrade(engine, cli.parse_args().apply)
