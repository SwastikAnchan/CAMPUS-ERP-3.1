from datetime import datetime
from fastapi import HTTPException
from sqlalchemy import or_, select
from app.models.services import Office, TermChoice
from app.models.all_models import (
    Semester,
    Subject,
    Attendance,
    Registration,
    Student,
    TimetableSlot,
)
from app.utils.enums import UserRole


def office(db, user):
    if hasattr(user,"active_office"): return user.active_office
    grant = db.get(Office, user.id)
    if grant and (
        (grant.name == "SUPER_ADMIN" and user.role == UserRole.ADMIN)
        or (grant.name in ("HOD", "EXAM_CELL") and user.role == UserRole.FACULTY)
    ):
        return grant.name
    return user.role.value


def term_for(db, student, number):
    chosen = db.get(TermChoice, (student.id, number))
    if chosen:
        return db.get(Semester, chosen.term_id)
    terms = (
        db.query(Semester)
        .filter_by(semester_number=number)
        .order_by(Semester.academic_year.desc())
    )
    registered = (
        terms.join(Registration)
        .filter(
            Registration.student_id == student.id, Registration.status == "APPROVED"
        )
        .first()
    )
    if registered:
        return registered
    recorded = (
        terms.join(Subject)
        .join(Attendance)
        .filter(Attendance.student_id == student.id)
        .first()
    )
    if recorded:
        return recorded
    options = terms.limit(2).all()
    if len(options) == 1:
        return options[0]
    if student.admission_year:
        year = student.admission_year + (number - 1) // 2
        return terms.filter_by(academic_year=f"{year}-{year + 1}").first()
    return None


def in_term(term_id, number):
    # Exact registration takes priority. Preserve unregistered legacy rosters
    # only when the semester has a single academic year.
    from sqlalchemy import func

    count = (
        select(func.count(Semester.id))
        .where(Semester.semester_number == number)
        .scalar_subquery()
    )
    selected = select(TermChoice.student_id).where(TermChoice.number == number)
    assigned = selected.where(TermChoice.term_id == term_id)
    registered = (
        select(Registration.student_id)
        .join(Semester)
        .where(Semester.semester_number == number, Registration.status == "APPROVED")
    )
    correct = registered.where(Registration.semester_id == term_id)
    return or_(
        Student.id.in_(assigned),
        Student.id.notin_(selected)
        & or_(Student.id.in_(correct), (count == 1) & Student.id.notin_(registered)),
    )


def lecture_visible(slot_id, student_id):
    from app.models.academic import LectureGroup, LectureGroupMember

    grouped = select(LectureGroup.slot_id).where(LectureGroup.slot_id == slot_id)
    membership = select(LectureGroupMember.slot_id).where(
        LectureGroupMember.slot_id == slot_id, LectureGroupMember.student_id == student_id,
    )
    return or_(~grouped.correlate(TimetableSlot).exists(),
               membership.correlate(TimetableSlot, Student).exists())


def student_slots(db, student):
    from app.api.routes.faculty_portal import cohort_matches

    term = term_for(db, student, student.current_semester)
    return db.query(TimetableSlot).filter(
        cohort_matches(student.branch, student.current_semester, student.section),
        lecture_visible(TimetableSlot.id, student.id),
        TimetableSlot.subject_id.in_(
            select(Subject.id).where(Subject.semester_id == (term.id if term else -1))
        ),
    )
