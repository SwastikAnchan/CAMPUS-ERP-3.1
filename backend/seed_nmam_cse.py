"""Import the published NMAMIT CSE faculty directory and Semester 1–7 curriculum."""

import argparse
import json
from collections import Counter
from pathlib import Path
from secrets import token_urlsafe

from sqlalchemy import func, or_

from app.core.cohorts import BRANCHES, normalize_branch
from app.core.security import get_password_hash
from app.db.database import SessionLocal, serialize_writes
from app.db.init_db import init_db
from app.core.exams import infer
from app.models.all_models import Faculty, Semester, Subject, User
from app.models.nmam_cse import NMAMCSECurriculumEntry, NMAMCSEFacultyProfile
from app.utils.enums import UserRole

CATALOG = Path(__file__).resolve().parent / "data" / "nmam_cse_catalog.json"
CSE = BRANCHES["CSE"]


def import_catalog(db, catalog, intake_year):
    counts = Counter()
    conflicts = []
    serialize_writes(db, "accounts")
    serialize_writes(db, "schedule")
    demo_contacts = {
        fac.id: (fac, user.email) for fac, user in db.query(Faculty, User).join(User, User.id == Faculty.user_id)
        .filter(User.role == UserRole.FACULTY, func.lower(User.email).endswith("@nmamit.example"))
    }
    for record in catalog["faculty"]:
        profile = db.get(NMAMCSEFacultyProfile, record["site_id"])
        if profile is None:
            profile = NMAMCSEFacultyProfile(site_id=record["site_id"])
            db.add(profile)
            counts["faculty_profiles_added"] += 1
        profile.name = record["name"]
        if profile.faculty_id in demo_contacts:
            linked, address = demo_contacts[profile.faculty_id]
            linked.email = address
            record = {**record, "email": address}
        profile.email = record["email"]
        profile.designation = record["designation"]
        profile.details = record
        if profile.faculty_id is None:
            local_id = "NMAM-" + record["site_id"]
            user = db.query(User).filter(or_(
                func.lower(User.email) == record["email"],
                func.lower(User.username) == local_id.lower(),
            )).order_by(User.id).limit(2).all()
            existing_faculty = db.query(Faculty).filter(func.lower(Faculty.email) == record["email"]).first()
            if len(user) == 1 and user[0].role == UserRole.FACULTY and user[0].faculty_profile and (
                user[0].email.lower() == record["email"]
            ):
                profile.faculty_id = user[0].faculty_profile.id
                counts["existing_accounts_linked"] += 1
            elif existing_faculty and existing_faculty.user.role == UserRole.FACULTY and not user:
                profile.faculty_id = existing_faculty.id
                counts["existing_accounts_linked"] += 1
            elif user or existing_faculty or db.query(Faculty.id).filter_by(employee_id=local_id).first():
                conflicts.append(f"{record['site_id']} has an account identity conflict. The directory entry was imported separately.")
            else:
                account = User(username=local_id.lower(), email=record["email"], phone=record["phone"],
                               role=UserRole.FACULTY, is_active=False, password_hash=get_password_hash(token_urlsafe(48)))
                account.faculty_profile = Faculty(employee_id=local_id, full_name=record["name"],
                                                  email=record["email"], phone=record["phone"],
                                                  department=CSE, designation=record["designation"])
                db.add(account)
                db.flush()
                profile.faculty_id = account.faculty_profile.id
                profile.directory_only = True
                counts["directory_accounts_added"] += 1
        db.flush()

    terms = {}
    for number in range(1, 8):
        start = intake_year + (number - 1) // 2
        year = f"{start}-{start+1}"
        term = db.query(Semester).filter_by(semester_number=number, academic_year=year).first()
        if term is None:
            term = Semester(semester_number=number, academic_year=year, is_current=False)
            db.add(term)
            counts["terms_added"] += 1
            db.flush()
        terms[number] = term

    for index, row in enumerate(catalog["curriculum"], 1):
        term = terms[row["semester"]]
        # The internship is completed in the first year and formally graded in Semester 4.
        subject_term = terms[4] if row["code"] == "UC1001-1" else term
        subject = None
        if row["code"]:
            subject = db.query(Subject).filter(func.upper(Subject.subject_code) == row["code"]).first()
            if subject is None:
                subject = Subject(course_type=infer(row), subject_code=row["code"], subject_name=row["title"],
                                  semester_id=subject_term.id, branch=CSE, credits=row["credits"])
                db.add(subject)
                db.flush()
                counts["subjects_added"] += 1
            else:
                try:
                    branch = normalize_branch(subject.branch)
                except ValueError:
                    branch = subject.branch
                if branch != CSE or subject.semester_id != subject_term.id:
                    conflicts.append(f"{row['code']} already belongs to a different CampusERP term or branch. Existing subject preserved.")
                    subject = None
                elif subject.credits != row["credits"]:
                    conflicts.append(f"{row['code']} has different credits in CampusERP. Existing subject preserved.")
        entry_id = f"{intake_year}-scheme-{index:02}"
        detail = {**row, "intake_year": intake_year, "academic_year": term.academic_year,
                  "source": catalog["syllabus_filename"]}
        save_course(db, entry_id, detail, counts, subject.id if subject else None)

    for group in ("professional_electives", "open_electives"):
        for row in catalog[group]:
            detail = {**row, "source": catalog["syllabus_filename"]}
            save_course(db, f"{row['category']}-{row['code']}", detail, counts)
    return counts, list(dict.fromkeys(conflicts))


def save_course(db, entry_id, detail, counts, subject_id=None):
    entry = db.get(NMAMCSECurriculumEntry, entry_id)
    if entry is None:
        entry = NMAMCSECurriculumEntry(entry_id=entry_id)
        db.add(entry)
        counts["curriculum_entries_added"] += 1
    entry.semester = detail.get("semester")
    entry.code = detail.get("code")
    entry.title = detail["title"]
    entry.category = detail["category"]
    entry.subject_id = subject_id
    entry.details = detail
    db.flush()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--intake-year", type=int, default=2024, help="first academic year (default: 2024)")
    parser.add_argument("--dry-run", action="store_true", help="roll back the import after checking it")
    args = parser.parse_args()
    if not 2000 <= args.intake_year <= 2100:
        parser.error("Enter an intake year from 2000 to 2100.")
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    init_db()
    with SessionLocal() as db:
        counts, conflicts = import_catalog(db, catalog, args.intake_year)
        db.rollback() if args.dry_run else db.commit()
    print("Dry run rolled back." if args.dry_run else "NMAMIT CSE import committed.")
    for key in ("faculty_profiles_added", "directory_accounts_added", "existing_accounts_linked",
                "terms_added", "subjects_added", "curriculum_entries_added"):
        print(f"{key}: {counts[key]}")
    for notice in conflicts:
        print(notice)


if __name__ == "__main__":
    main()
