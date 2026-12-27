"""Add application recovery and queue fields without replacing existing records."""

import argparse

from alembic.migration import MigrationContext
from alembic.operations import Operations, ops
from sqlalchemy import inspect

from app.db.database import engine
from app.models.all_models import StudentApplication
from migrate_exams import backup

TABLE = StudentApplication.__table__
COLUMNS = (
    "resubmission_count", "resubmitted_at", "access_failures",
    "access_locked_until", "recovery_digest", "recovery_expires_at",
)
INDEX_NAME = "ix_application_review_queue"


def changes(connection):
    inspector = inspect(connection)
    if not inspector.has_table(TABLE.name):
        raise SystemExit("Run the prior CampusERP migrations before this update.")
    existing_columns = {column["name"] for column in inspector.get_columns(TABLE.name)}
    missing_index = INDEX_NAME not in {index["name"] for index in inspector.get_indexes(TABLE.name)}
    return [name for name in COLUMNS if name not in existing_columns], missing_index


def upgrade(connection):
    missing, missing_index = changes(connection)
    operations = Operations(MigrationContext.configure(connection))
    for name in missing:
        operations.invoke(ops.AddColumnOp(TABLE.name, TABLE.c[name]))
    if missing_index:
        index = next(index for index in TABLE.indexes if index.name == INDEX_NAME)
        operations.invoke(ops.CreateIndexOp.from_index(index))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    with engine.connect() as connection:
        missing, missing_index = changes(connection)
    print(engine.url.database, "missing columns:", missing, "missing queue index:", missing_index)
    if args.apply and (missing or missing_index):
        backup()
        with engine.begin() as connection:
            upgrade(connection)
