from app.db.database import SessionLocal
from app.models.all_models import Student, Fee, Mark, Registration, Attendance, Semester, Subject

import argparse
from sqlalchemy import inspect, func
from app.models.all_models import TimetableSlot, Faculty, User, Enrollment
from app.models.exams import Release
from app.models.nmam_cse import NMAMCSEFacultyProfile as Profile


def audit(db):
    inspector = inspect(db.get_bind())
    for table, fields in {
        "timetable_slots": {"faculty_id": "faculty", "subject_id": "subjects"},
        "subjects": {"semester_id": "semesters"},
        "nmam_cse_faculty_profiles": {"faculty_id": "faculty"},
        "exam_releases": {"slot_id": "timetable_slots"},
    }.items():
        links = {(tuple(k["constrained_columns"]), k["referred_table"]) for k in inspector.get_foreign_keys(table)}
        for key, target in fields.items():
            if ((key,), target) not in links:
                print(f"Missing foreign key on {table}.{key} to {target}")
    for table, key in {
        "exam_scores": ["student_id", "subject_id", "code"],
        "attendance": ["student_id", "subject_id", "date", "class_number"],
        "semesters": ["semester_number", "academic_year"],
        "subjects": ["subject_code"],
    }.items():
        unique = inspector.get_unique_constraints(table)
        unique += [index for index in inspector.get_indexes(table) if index["unique"]]
        if not any(set(item["column_names"]) == set(key) for item in unique):
            print(f"Missing unique constraint on {table} {key}")
    duplicates = db.query(Enrollment.student_id, Enrollment.subject_id, Enrollment.semester_id).group_by(
        Enrollment.student_id, Enrollment.subject_id, Enrollment.semester_id
    ).having(func.count() > 1).count()
    print("Duplicate enrollment groups:", duplicates)
    missing = db.query(Release).outerjoin(TimetableSlot, Release.slot_id == TimetableSlot.id).filter(TimetableSlot.id.is_(None)).count()
    print("Releases with missing timetable references:", missing)
    contacts = db.query(Profile, Faculty, User).join(Faculty, Profile.faculty_id == Faculty.id).join(User, Faculty.user_id == User.id)
    mismatch = sum(len({p.email, p.details.get("email"), f.email, u.email}) != 1 for p, f, u in contacts)
    print("Linked faculty contact mismatches:", mismatch)


def student_report(db, usn):
    s = db.query(Student).filter(Student.enrollment_number == usn).first()
    if not s:
        raise SystemExit("Student not found. Check the USN.")
    print(f"Student: {s.full_name} (ID {s.id})")
    print(f"  Current Semester: {s.current_semester}")
    print(f"  Admission Year: {s.admission_year}")
    print(f"  College ID: {s.college_id}")
    print(f"  Branch: {s.branch}")
    print(f"  Section: {s.section}")
    print(f"  Email: {s.email}")

    fees = db.query(Fee).filter(Fee.student_id == s.id).all()
    print(f"\nFees ({len(fees)} records):")
    for f in fees:
        sem = db.query(Semester).filter(Semester.id == f.semester_id).first()
        sem_num = sem.semester_number if sem else f.semester_id
        acad = sem.academic_year if sem else "N/A"
        print(f"  Sem {sem_num} ({acad}): Total {f.total_fee}, Paid {f.amount_paid}, Status {f.payment_status.value}")

    regs = db.query(Registration).filter(Registration.student_id == s.id).all()
    print(f"\nRegistrations ({len(regs)} records):")
    for r in regs:
        sem = db.query(Semester).filter(Semester.id == r.semester_id).first()
        sem_num = sem.semester_number if sem else r.semester_id
        print(f"  Sem {sem_num} ({r.academic_year}): {r.status} - {r.registration_number}")

    marks = db.query(Mark).filter(Mark.student_id == s.id).all()
    print(f"\nMarks ({len(marks)} records):")
    for m in marks[:5]:
        sub = db.query(Subject).filter(Subject.id == m.subject_id).first()
        sub_code = sub.subject_code if sub else "N/A"
        print(f"  {sub_code}: {m.assessment_type.value} -> {m.marks}/{m.maximum_marks}")

    atts = db.query(Attendance).filter(Attendance.student_id == s.id).all()
    print(f"\nAttendance ({len(atts)} records)")
    sem_atts = {}
    for a in atts:
        sub = db.query(Subject).filter(Subject.id == a.subject_id).first()
        if sub:
            sem = db.query(Semester).filter(Semester.id == sub.semester_id).first()
            if sem:
                sem_atts[sem.semester_number] = sem_atts.get(sem.semester_number, 0) + 1
    print("  Attendance by semester:", sem_atts)



if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Read-only CampusERP consistency checks")
    parser.add_argument("--usn", help="Include a private report for this student")
    args = parser.parse_args()
    with SessionLocal() as db:
        audit(db)
        if args.usn:
            student_report(db, args.usn)
