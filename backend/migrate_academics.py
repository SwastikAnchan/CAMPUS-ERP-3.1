"""Offline MySQL 8.4 migration. Default mode reads only. Stop all writers first."""
import argparse
from sqlalchemy import inspect, text
from app.db.database import engine
from app.models.services import AssignmentPDF
from app.utils.enums import AssessmentType
from migrate_exams import backup
from migrate_final_review import upgrade as applications

OLD = {f"IA{i}": f"MSE{i}" for i in range(1, 4)}
NEW = [item.value for item in AssessmentType]
CHECKS = [
    ("assignment_submissions", "ck_submission_grade", "grade IS NULL OR grade >= 0"),
    ("lab_blocks", "ck_lab_staff_period", "batch > 0 AND period BETWEEN 1 AND 15 AND `lead` <> assistant"),
]
FIELDS = [("marks", "assessment_type"), ("exam_scores", "code")]


def inspect_data(c):
    def count(sql):
        return c.execute(text(sql)).scalar_one()
    issues = []
    for table, field in FIELDS:
        # Group by the prospective code before changing either source.
        proposed = f"CASE WHEN {field} IN ('IA1','IA2','IA3') THEN CONCAT('MSE',RIGHT({field},1)) ELSE {field} END"
        n = count(f"""SELECT COUNT(*) FROM (SELECT student_id,subject_id,{proposed} AS proposed
            FROM {table} GROUP BY student_id,subject_id,proposed HAVING COUNT(*)>1) duplicates""")
        if n:
            issues.append(f"{table}: {n} duplicate target keys")
        print(table, "rows to rename", count(f"SELECT COUNT(*) FROM {table} WHERE {field} IN ('IA1','IA2','IA3')"))
    values = set(c.execute(text("SELECT DISTINCT assessment_type FROM marks")).scalars())
    if values - set(NEW) - set(OLD):
        issues.append("Unexpected or missing assessment type")
    for table, name, expr in CHECKS:
        if count(f"SELECT COUNT(*) FROM {table} WHERE NOT ({expr})"):
            issues.append(name)
    if count("SELECT COUNT(*) FROM assignment_submissions WHERE submitted IS NULL"):
        issues.append("Missing submission timestamps")
    for table in ("store_orders", "store_books"):
        if inspect(c).has_table(table):
            print("Will DROP after backup:", table, count(f"SELECT COUNT(*) FROM {table}"), "rows")
    if issues:
        raise SystemExit("Stopped before writes. Resolve: " + ", ".join(issues))


def migrate(c):
    def sql(stmt):
        c.execute(text(stmt))
    column = next(x for x in inspect(c).get_columns("marks") if x["name"] == "assessment_type")
    if getattr(column["type"], "enums", []) != NEW or column["nullable"]:
        sql("ALTER TABLE marks MODIFY assessment_type VARCHAR(40) NOT NULL")
    for table, field in FIELDS:
        for old, new in OLD.items():
            c.execute(text(f"UPDATE {table} SET {field}=:new WHERE {field}=:old"), dict(old=old,new=new))
    if getattr(column["type"], "enums", []) != NEW or column["nullable"]:
        sql("ALTER TABLE marks MODIFY assessment_type ENUM(" + ",".join(map(repr, NEW)) + ") NOT NULL")
    for table, name, expr in CHECKS:
        if name not in {i["name"] for i in inspect(c).get_check_constraints(table)}:
            sql(f"ALTER TABLE {table} ADD CONSTRAINT {name} CHECK ({expr})")
    if any(x["name"] == "submitted" and x["nullable"] for x in inspect(c).get_columns("assignment_submissions")):
        sql("ALTER TABLE assignment_submissions MODIFY submitted DATETIME NOT NULL")
    AssignmentPDF.__table__.create(c, checkfirst=True)
    applications(c)
    sql("DROP TABLE IF EXISTS store_orders")
    sql("DROP TABLE IF EXISTS store_books")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    if engine.dialect.name != "mysql":
        raise SystemExit("Use MySQL 8.4 for this migration.")
    print("Database:", engine.url.database)
    with engine.connect() as conn:
        inspect_data(conn)
    if args.apply:
        backup()
        with engine.begin() as conn:
            inspect_data(conn)
            migrate(conn)
        print("Migration complete")
    else:
        print("Preview only. No changes made.")
