from collections import defaultdict
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.routes.faculty_portal import assigned_slots, branch_key, cohort_matches, student_section_for_slot
from app.core.dependencies import get_current_user
from app.core.pdf_reports import pdf_report
from app.db.database import get_db
from app.models.all_models import Attendance, Student, Subject, TimetableSlot, User
from app.utils.enums import AttendanceStatus, UserRole

router = APIRouter()


def report_student(db, user, student_id):
    if user.role == UserRole.STUDENT:
        student = user.student_profile
        if not student or (student_id is not None and student.id != student_id):
            raise HTTPException(404, "Student not found.")
        return student
    student = db.get(Student, student_id) if student_id else None
    if not student:
        raise HTTPException(404, "Student not found.")
    return student


def scoped_subjects(db, user, student, term):
    from app.core.campus import term_for, lecture_visible
    selected = term_for(db, student, term)
    query = db.query(Subject).filter(Subject.semester_id == (selected.id if selected else -1))
    if user.role == UserRole.FACULTY:
        scope = assigned_slots(db, user).filter(
            cohort_matches(student.branch, student.current_semester, student.section),
            lecture_visible(TimetableSlot.id, student.id),
        ).with_entities(TimetableSlot.subject_id)
        query = query.filter(Subject.id.in_(scope.statement))
        if not query.first():
            raise HTTPException(403, "No assigned subject for this student and semester.")
    return query


@router.get("/marksheet")
def marksheet(semester: int = Query(ge=1, le=12), student_id: int | None = None,
              user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    student = report_student(db, user, student_id)
    subjects = scoped_subjects(db, user, student, semester)
    from app.api.routes.exams import academic_data
    rows = []
    for item in academic_data(db, [student], subjects.all(), public=user.role == UserRole.STUDENT, show_see=False):
        if not item["scores"]:
            continue
        for code, entry in sorted(item["scores"].items()):
            score = entry["score"] if entry["score"] is not None else entry["status"]
            rows.append([item["code"], item["subject"], code, score, entry["maximum"]])
        for name, score in item["breakdown"].items():
            rows.append([item["code"], "Group contribution", name, score, ""])
        if item["theory"] is not None:
            rows.append([item["code"], "Scaled theory", "", item["theory"], ""])
        rows.append([item["code"], "Final CIE", "", item["cie"] if item["cie"] is not None else "Pending", item["maximum"]])
    if not rows:
        rows.append(["", "No marks available yet", "", "", ""])
    return pdf_report("marksheet.pdf", f"Semester {semester} internal assessment",
                      [f"{student.full_name} | {student.enrollment_number} | {student.branch}"],
                      ["Code", "Subject", "Component", "Score", "Maximum"], rows)


def attendance_count(records, policy):
    total = len(records)
    present = sum(record.status == AttendanceStatus.PRESENT for record in records)
    pct = present / total * 100 if total else 0
    level = ""
    if total and pct < policy.attendance:
        level = "Critical" if pct <= policy.attendance - policy.condone else "Warning"
    return present, total, f"{pct:.1f}%" if total else "—", level


def in_date_range(query, start, end):
    if start and end and start > end:
        raise HTTPException(422, "Start date must be on or before end date.")
    if start:
        query = query.filter(Attendance.date >= start)
    if end:
        query = query.filter(Attendance.date <= end)
    return query


@router.get("/attendance/student")
def student_attendance(semester: int = Query(ge=1, le=12), student_id: int | None = None,
                       start: date | None = None, end: date | None = None,
                       user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    student = report_student(db, user, student_id)
    subjects = scoped_subjects(db, user, student, semester)
    rows_by_subject = defaultdict(list)
    query = db.query(Attendance).filter(Attendance.student_id == student.id,
                                        Attendance.subject_id.in_(subjects.with_entities(Subject.id).statement))
    for entry in in_date_range(query, start, end).all():
        rows_by_subject[entry.subject_id].append(entry)
    from app.core.exams import rules
    policy = rules(db)
    rows = [(subject.subject_code, subject.subject_name, *attendance_count(rows_by_subject[subject.id], policy))
            for subject in subjects.order_by(Subject.subject_code) if rows_by_subject[subject.id]]
    details = [f"{student.full_name} | USN {student.enrollment_number} | Semester {semester}",
               f"Date range {start or 'Any'} to {end or 'Any'}"]
    if not rows:
        details.append("No attendance recorded in this range.")
    return pdf_report("student-attendance.pdf", "Student attendance report", details,
                      ["Code", "Subject", "Attended", "Total", "Attendance", "Shortage"], rows)


@router.get("/attendance/class")
def class_attendance(subject_id: int, branch: str, semester: int = Query(ge=1, le=12), section: str = Query(),
                     start: date = Query(), end: date = Query(),
                     user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.role not in (UserRole.FACULTY, UserRole.ADMIN):
        raise HTTPException(403, "Staff role required.")
    slot = assigned_slots(db, user).filter(cohort_matches(branch, semester, section),
                                          TimetableSlot.subject_id == subject_id).first()
    if not slot:
        raise HTTPException(403, "This subject and cohort are outside your assignments.")
    from app.core.campus import in_term, lecture_visible
    students = db.query(Student).filter(in_term(db.get(Subject,subject_id).semester_id,slot.semester),branch_key(Student.branch) == branch_key(slot.branch),
        Student.current_semester == slot.semester, student_section_for_slot(slot))
    if user.role == UserRole.FACULTY:
        students = students.filter(lecture_visible(slot.id, Student.id))
    data = in_date_range(db.query(Attendance).filter(
        Attendance.subject_id == subject_id, Attendance.student_id.in_(students.with_entities(Student.id).statement),
    ), start, end).all()
    by_student = defaultdict(list)
    for record in data:
        by_student[record.student_id].append(record)
    from app.core.exams import rules
    policy = rules(db)
    rows = [(student.enrollment_number, student.full_name, *attendance_count(by_student[student.id], policy))
            for student in students.order_by(Student.enrollment_number)]
    return pdf_report("class-attendance.pdf", "Class attendance report",
                      [f"{slot.subject_name} | {slot.branch} | Semester {semester}, Section {slot.section}",
                       f"Date range {start} to {end}"],
                      ["USN", "Student", "Attended", "Total", "Attendance", "Shortage"], rows)
