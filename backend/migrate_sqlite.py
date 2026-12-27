"""Copy a legacy SQLite database into a newly initialized, empty CampusERP database."""

import argparse
import json
import re
from collections import defaultdict
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

from sqlalchemy import MetaData, create_engine, inspect, select
from sqlalchemy.engine import URL

from app.core.cohorts import normalize_branch, normalize_section
from app.db.database import Base, engine
from app.db.init_db import init_db
from app.models.all_models import FeePayment, TimetableSlot, User, WriteLock


def amount(value):
    return Decimal(str(value or 0)).quantize(Decimal("0.01"))


def normalized_branch(value):
    if not value:
        return value
    try:
        return normalize_branch(value)
    except ValueError:
        # Preserve older program names. An administrator can move students to a current program.
        return " ".join(value.strip().split())


def period_time(value):
    parts = re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*(AM|PM)?\s*", value, flags=re.I)
    if not parts:
        raise ValueError(f"Unsupported timetable time {value!r}. Correct it in a copy of the source database.")
    hour, minute = int(parts[1]), int(parts[2])
    if parts[3]:
        hour = hour % 12 + (12 if parts[3].upper() == "PM" else 0)
    if not (0 <= hour < 24 and 0 <= minute < 60):
        raise ValueError(f"Invalid timetable time {value!r}.")
    return f"{hour:02d}:{minute:02d}"


def convert(source_path, target, faculty_mapping):
    if not source_path.is_file():
        raise ValueError("The source SQLite file does not exist.")
    source = create_engine(URL.create("sqlite", database=f"file:{source_path.as_posix()}",
                                      query={"mode": "ro", "uri": "true"}))
    previous = MetaData()
    previous.reflect(source)
    if "users" not in previous.tables:
        raise ValueError("The source is not a CampusERP SQLite database.")
    if "failed_logins" in previous.tables["users"].c:
        raise ValueError("The source already uses the upgraded schema.")
    init_db(target)
    excluded = {WriteLock.__tablename__, "exam_policy"}
    with source.connect() as old, target.begin() as new:
        for table in Base.metadata.sorted_tables:
            if table.name not in excluded and new.execute(select(table).limit(1)).first():
                raise ValueError("The target must be empty. Create a separate database for this import.")
        staff_by_name = defaultdict(list)
        staff_ids = set()
        subjects_by_code = {}
        receipts = set()
        legacy_payments = []
        semester_copies = {}
        term_ids = {}
        for table in Base.metadata.sorted_tables:
            if table.name in excluded or table.name not in previous.tables:
                continue
            if table.name == "password_reset_codes":
                # Reset credentials are specific to the source installation.
                continue
            rows = old.execute(select(previous.tables[table.name])).mappings().all()
            unique_records = {}
            imported = 0
            for original in sorted(rows, key=lambda item: item.get("id", 0)):
                data = {key: value for key, value in original.items() if key in table.c}
                if "branch" in data:
                    data["branch"] = normalized_branch(data["branch"])
                if "section" in data:
                    data["section"] = normalize_section(data["section"])
                if "target_branch" in data:
                    data["target_branch"] = normalized_branch(data["target_branch"])
                if data.get("target_section"):
                    data["target_section"] = normalize_section(data["target_section"])
                if table.name == "semesters":
                    key = (data["semester_number"], data["academic_year"])
                    if key in term_ids:
                        semester_copies[data["id"]] = term_ids[key]
                        continue
                    term_ids[key] = data["id"]
                if "semester_id" in data:
                    data["semester_id"] = semester_copies.get(data["semester_id"], data["semester_id"])
                if table.name == "faculty":
                    staff_ids.add(data["id"])
                    staff_by_name[data["full_name"].strip().casefold()].append(data["id"])
                elif table.name == "subjects":
                    subjects_by_code[data["subject_code"].strip().upper()] = data["id"]
                elif table.name == TimetableSlot.__tablename__:
                    name = (original.get("faculty_name") or "").strip()
                    candidate_ids = staff_by_name.get(name.casefold(), [])
                    faculty_id = data.get("faculty_id") or faculty_mapping.get(str(data["id"]))
                    if not faculty_id and len(candidate_ids) == 1:
                        faculty_id = candidate_ids[0]
                    subject_id = subjects_by_code.get((data.get("subject_code") or "").strip().upper())
                    if faculty_id not in staff_ids or not subject_id:
                        raise ValueError(f"Timetable slot {data['id']} has no clear instructor or subject. "
                                         "Provide a faculty mapping and correct the subject code in a source copy.")
                    data.update(faculty_id=faculty_id, subject_id=subject_id,
                                start_time=period_time(data["start_time"]), end_time=period_time(data["end_time"]))
                elif table.name in ("attendance", "marks", "fees", "registrations"):
                    if table.name == "attendance":
                        data["class_number"] = data.get("class_number") or 1
                        data["edit_count"] = data.get("edit_count") or 0
                        key = tuple(data[field] for field in ("student_id", "subject_id", "date", "class_number"))
                        equality = ("status",)
                    elif table.name == "marks":
                        if data["assessment_type"] in ("IA1", "IA2", "IA3"):
                            data["assessment_type"] = "MSE" + data["assessment_type"][-1]
                        key = tuple(data[field] for field in ("student_id", "subject_id", "assessment_type"))
                        data["maximum_marks"] = data.get("maximum_marks") or 30
                        equality = ("marks", "maximum_marks")
                    else:
                        key = (data["student_id"], data["semester_id"])
                        equality = ("total_fee", "amount_paid") if table.name == "fees" else ("registration_number",)
                    earlier = unique_records.get(key)
                    if earlier is not None:
                        if any(earlier.get(field) != data.get(field) for field in equality):
                            raise ValueError(f"Conflicting {table.name} rows {earlier['id']} and {data['id']}. "
                                             "Resolve the duplicates in a source copy.")
                        continue
                    unique_records[key] = data
                if table.name == "fees":
                    total, paid = amount(data["total_fee"]), amount(data.get("amount_paid"))
                    if not 0 <= paid <= total:
                        raise ValueError(f"Fee statement {data['id']} has an invalid balance.")
                    heads = {"Tuition and academic fees": str(total)}
                    data.update(total_fee=total, amount_paid=paid, fee_heads=heads)
                    if paid and data.get("payment_date"):
                        receipt = data.get("receipt_number")
                        if not receipt or len(receipt) > 64 or receipt.casefold() in receipts:
                            receipt = f"NMAM-{uuid4().hex.upper()}"
                        receipts.add(receipt.casefold())
                        data["receipt_number"] = receipt
                        legacy_payments.append(dict(fee_id=data["id"], receipt_number=receipt,
                            payment_reference=f"LEGACY-{data['id']}", mode="OFFLINE", amount=paid,
                            balance=total-paid, fee_heads=heads, paid_on=data["payment_date"]))
                new.execute(table.insert().values(**data))
                imported += 1
            if imported:
                print(f"{table.name}: {imported}")
        if legacy_payments:
            new.execute(FeePayment.__table__.insert(), legacy_payments)
        from sqlalchemy.orm import Session
        from app.core.exams import upgrade
        with Session(bind=new) as db:
            upgrade(db)
            db.commit()
    source.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--faculty-map", type=Path, help="JSON object mapping legacy slot IDs to faculty IDs")
    args = parser.parse_args()
    mapping = json.loads(args.faculty_map.read_text(encoding="utf-8")) if args.faculty_map else {}
    try:
        convert(args.source.resolve(), engine, mapping)
    except (ValueError, RuntimeError) as exc:
        raise SystemExit(str(exc)) from None
    print("Migration committed.")


if __name__ == "__main__":
    main()
