from datetime import date, time
from decimal import Decimal
import csv
from io import StringIO
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field, FiniteFloat, StringConstraints, field_validator, model_validator
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload
from sqlalchemy.exc import IntegrityError
from typing import Annotated, Literal

from app.core.accounts import create_account
from app.core.audit import audit
from app.core.payments import collect_payment
from app.core.cohorts import BRANCHES, normalize_branch, normalize_section, normalize_semester
from app.api.routes.faculty_portal import cohort_matches
from app.core.dependencies import require_role
from app.db.database import get_db, serialize_writes
from app.models.all_models import (
    Faculty, Fee, FeePayment, AuditLog, PasswordResetCode, Registration, Semester, 
    Student, Subject, TimetableSlot, User,
)
from app.models.nmam_cse import NMAMCSEFacultyProfile
from app.schemas.auth import RegisterRequest
from app.utils.enums import FeeStatus, UserRole

admin_user = require_role([UserRole.ADMIN])
from app.api.list_route import CollectionRoute

router = APIRouter(route_class=CollectionRoute, dependencies=[Depends(admin_user)])
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Weekday = Literal["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


@router.get("/directory")
def directory(db: Session = Depends(get_db)):
    profiles = {row.faculty_id: row for row in db.query(NMAMCSEFacultyProfile)
                if row.faculty_id is not None}
    schedulable = {faculty_id for faculty_id, profile in profiles.items() if profile.directory_only}
    subjects = db.query(Subject, Semester).join(Semester, Subject.semester_id == Semester.id)
    subjects = subjects.order_by(Semester.academic_year.desc(), Semester.semester_number, Subject.subject_code)

    return {
        "branches": sorted(BRANCHES.values()),
        "subjects": [{"id": subject.id, "code": subject.subject_code, "name": subject.subject_name,
                      "branch": subject.branch, "credits": subject.credits or 0,
                      "semester": term.semester_number, "academic_year": term.academic_year}
                     for subject, term in subjects],
        "students": [{"id": s.id, "name": s.full_name, "campus_id": s.enrollment_number,
                      "branch": s.branch, "section": s.section, "semester": s.current_semester,
                      "active": s.user.is_active, "user_id": s.user_id} for s in db.query(Student).options(joinedload(Student.user)).order_by(Student.enrollment_number)],
        "faculty": [{"id": f.id, "name": f.full_name, "campus_id": f.employee_id, "active": f.user.is_active, "user_id": f.user_id,
                     "schedulable": f.user.is_active or f.id in schedulable,
                     "published_subject_matches": profiles[f.id].details.get("published_subject_matches", [])
                     if f.id in profiles else []}
                    for f in db.query(Faculty).options(joinedload(Faculty.user)).join(User).filter(User.role == UserRole.FACULTY).order_by(Faculty.full_name)],
        "semesters": [{"id": s.id, "label": f"Semester {s.semester_number} · {s.academic_year}"}
                      for s in db.query(Semester).order_by(Semester.academic_year.desc(), Semester.semester_number)],
        "classes": [{"id": t.id, "subject": t.subject_name, "branch": t.branch, "section": t.section,
                     "semester": t.semester, "faculty": t.faculty_name, "day": t.day_of_week,
                     "time": t.start_time, "end": t.end_time, "room": t.room_number, "period": t.period_number,
                     "faculty_id": t.faculty_id, "subject_id": t.subject_id, "subject_code": t.subject_code, "academic_year": semester.academic_year} for t, semester in db.query(TimetableSlot, Semester).join(Subject, Subject.id == TimetableSlot.subject_id).join(Semester, Semester.id == Subject.semester_id).order_by(TimetableSlot.id.desc())],
    }


@router.post("/accounts", status_code=201)
def add_account(request: RegisterRequest, admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    if request.role not in (UserRole.STUDENT, UserRole.FACULTY):
        raise HTTPException(status_code=403, detail="Use the server provisioning command to create administrators.")
    user = create_account(request, db, commit=False)
    audit(db, admin.id, "ACCOUNT_CREATE", "user", user.id, role=user.role.value)
    db.commit()
    return {"message": f"Account created for {user.username}.", "id": user.id}


class ScheduleRequest(BaseModel):
    faculty_id: int = Field(gt=0)
    subject_id: int | None = Field(default=None, gt=0)
    semester: int = Field(ge=1, le=12)
    academic_year: str = Field(pattern=r"^\d{4}-\d{4}$")
    branch: Text
    section: Text
    subject_code: Text
    subject_name: Text
    credits: int = Field(default=3, ge=0, le=20)
    day: Weekday
    period: int = Field(ge=1, le=16)
    start: time
    end: time
    room: Text

    @field_validator("semester", mode="before")
    @classmethod
    def valid_semester(cls, value):
        return normalize_semester(value)

    @model_validator(mode="after")
    def validate_schedule(self):
        self.branch = normalize_branch(self.branch)
        self.section = normalize_section(self.section)
        if self.start.tzinfo or self.end.tzinfo:
            raise ValueError("Enter campus local times without a time zone.")
        if self.start.second or self.end.second or self.start.microsecond or self.end.microsecond:
            raise ValueError("Schedule times must use whole minutes.")
        if self.end <= self.start:
            raise ValueError("End time must be after start time.")
        first, last = map(int, self.academic_year.split("-"))
        if last != first + 1:
            raise ValueError("Enter consecutive academic years.")
        return self


def save_class(request: ScheduleRequest, admin: User, db: Session, slot_id: int | None = None, commit: bool = True):
    serialize_writes(db, "schedule")
    from app.api.routes.academic import check_theory,Lab
    check_theory(db,request)
    if slot_id and db.query(Lab).filter_by(slot=slot_id).first():
        raise HTTPException(409,"This class anchors a lab batch. Schedule a separate class.")
    slot = db.get(TimetableSlot, slot_id) if slot_id else None
    if slot_id and not slot:
        raise HTTPException(404, "Class not found.")
    directory_ids = db.query(NMAMCSEFacultyProfile.faculty_id).filter_by(directory_only=True).statement
    faculty = db.query(Faculty).join(User).filter(
        Faculty.id == request.faculty_id, User.role == UserRole.FACULTY,
        or_(User.is_active.is_(True), Faculty.id.in_(directory_ids)),
    ).first()
    if not faculty:
        raise HTTPException(status_code=404, detail="Schedulable faculty profile not found.")
    section = request.section.upper()
    code = request.subject_code.upper()
    start, end = request.start.strftime("%H:%M"), request.end.strftime("%H:%M")
    same_year = db.query(Subject.id).join(Semester).filter(Semester.academic_year == request.academic_year)
    slots = db.query(TimetableSlot).filter_by(day_of_week=request.day).filter(TimetableSlot.subject_id.in_(same_year.statement))
    if slot_id:
        slots = slots.filter(TimetableSlot.id != slot_id)
    match_cohort = cohort_matches(request.branch, request.semester, section)
    cohort = slots.filter(match_cohort)
    if cohort.filter_by(period_number=request.period).first() or slots.filter(
        TimetableSlot.start_time < end, TimetableSlot.end_time > start,
        or_(TimetableSlot.faculty_id == faculty.id, func.lower(TimetableSlot.room_number) == request.room.lower(), match_cohort),
    ).first():
        raise HTTPException(status_code=409, detail="The cohort, instructor, or room already has a class at that time.")

    semester = db.query(Semester).filter_by(
        semester_number=request.semester, academic_year=request.academic_year,
    ).first()
    if not semester:
        semester = Semester(semester_number=request.semester, academic_year=request.academic_year)
        db.add(semester)
        db.flush()
    subject = db.query(Subject).filter_by(subject_code=code).first()
    if subject and subject.semester_id != semester.id and not request.subject_id:
        code = f"{code}@{request.academic_year[:4]}"
        subject = db.query(Subject).filter_by(subject_code=code).first()
    if request.subject_id is not None and (not subject or subject.id != request.subject_id):
        raise HTTPException(409, "Subject selection changed. Refresh the catalog and choose again.")
    if subject and (subject.branch != request.branch or subject.semester_id != semester.id
                    or subject.subject_name != request.subject_name):
        raise HTTPException(status_code=409, detail="That subject code belongs to another subject or term.")
    if not subject:
        subject = Subject(subject_code=code, subject_name=request.subject_name, branch=request.branch,
                          semester_id=semester.id, credits=request.credits)
        db.add(subject)
        db.flush()
    if slot and (slot.subject_id != subject.id or slot.section != section or
                 slot.branch != request.branch or slot.semester != request.semester):
        from app.models.services import Activity
        if db.query(Activity.id).filter_by(slot_id=slot.id).first():
            raise HTTPException(409,"This class has coursework. Create a separate class for the new cohort.")
        from app.api.routes.exams import latest
        release = latest(db, slot)
        if release and release.state in {"Verified", "Published"}:
            raise HTTPException(409, "Return the original cohort to draft before moving this class.")
    values = {
        "faculty_id": faculty.id, "subject_id": subject.id, "semester": request.semester,
        "branch": request.branch, "section": section, "subject_code": code, "subject_name": request.subject_name,
        "day_of_week": request.day, "period_number": request.period, "start_time": start, "end_time": end,
        "room_number": request.room,
    }
    if slot:
        for field, value in values.items():
            setattr(slot, field, value)
    else:
        slot = TimetableSlot(**values)
        db.add(slot)
    db.flush()
    audit(db, admin.id, "CLASS_EDIT" if slot_id else "CLASS_CREATE", "timetable_slot", slot.id)
    if commit:
        db.commit()
    return {"message": "Class updated." if slot_id else "Class added to the timetable."}


@router.post("/classes", status_code=201)
def add_class(request: ScheduleRequest, admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    return save_class(request, admin, db)


@router.put("/classes/{slot_id}")
def edit_class(slot_id: int, request: ScheduleRequest, admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    return save_class(request, admin, db, slot_id)


class CohortEdit(BaseModel):
    branch: Text
    semester: int
    section: Text

    @model_validator(mode="before")
    @classmethod
    def normalize_values(cls, data):
        if isinstance(data, dict) and all(field in data for field in ("branch", "semester", "section")):
            return {**data, "branch": normalize_branch(str(data["branch"])),
                    "semester": normalize_semester(data["semester"]), "section": normalize_section(str(data["section"]))}
        return data


@router.patch("/students/{student_id}/cohort")
def edit_cohort(student_id: int, request: CohortEdit, admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    student = db.query(Student).filter_by(id=student_id).with_for_update().first()
    if not student:
        raise HTTPException(404, "Student not found.")
    before = [student.branch, student.current_semester, student.section]
    student.branch, student.current_semester, student.section = request.branch, request.semester, request.section
    audit(db, admin.id, "COHORT_CHANGE", "student", student.id, before=before, after=request.model_dump())
    db.commit()
    return {"message": "Student cohort updated."}


class AccountState(BaseModel):
    active: bool


@router.patch("/accounts/{user_id}/status")
def update_account_status(user_id: int, request: AccountState, admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    user = db.query(User).filter_by(id=user_id).with_for_update().first()
    if not user or user.role == UserRole.ADMIN:
        raise HTTPException(404, "Student or faculty account not found.")
    if user.is_active != request.active:
        from app.core.security import get_password_hash
        from secrets import token_urlsafe
        user.is_active = request.active
        if not request.active:
            # Revokes existing sessions and forces account recovery after reactivation.
            user.password_hash = get_password_hash(token_urlsafe(48))
            db.query(PasswordResetCode).filter_by(user_id=user.id, is_used=False).update({"is_used": True})
        user.locked_until = None
        user.failed_logins = 0
        audit(db, admin.id, "ACCOUNT_STATUS", "user", user.id, active=request.active)
        db.commit()
    return {"message": "Account status updated."}


class StudentTerm(BaseModel):
    student_id: int
    semester_id: int


def student_term(request: StudentTerm, db: Session):
    student = db.get(Student, request.student_id)
    semester = db.get(Semester, request.semester_id)
    if not student or not semester:
        raise HTTPException(status_code=404, detail="Student or term not found.")
    return student, semester


@router.post("/registrations", status_code=201)
def register_semester(request: StudentTerm, db: Session = Depends(get_db)):
    student, semester = student_term(request, db)
    db.query(Student.id).filter_by(id=student.id).with_for_update().one()
    if db.query(Registration.id).filter_by(student_id=student.id, semester_id=semester.id).first():
        raise HTTPException(status_code=409, detail="The student already has a registration for this term.")
    from app.models.services import TermChoice
    db.merge(TermChoice(student_id=student.id,number=semester.semester_number,term_id=semester.id))
    db.add(Registration(student_id=student.id, semester_id=semester.id,
                        academic_year=semester.academic_year, registration_number=f"REG-{uuid4().hex[:16].upper()}"))
    db.commit()
    return {"message": "Semester registration recorded."}


Money = Annotated[Decimal, Field(max_digits=12, decimal_places=2, ge=0)]


class FeeRequest(StudentTerm):
    total_fee: Money = Field(gt=0)
    amount_paid: Money | None = None
    fee_heads: dict[str, Money] | None = None

    @model_validator(mode="after")
    def validate_amounts(self):
        if self.amount_paid is not None and self.amount_paid > self.total_fee:
            raise ValueError("Amount paid cannot exceed the total fee.")
        if self.fee_heads is not None:
            if len(self.fee_heads) > 20 or any(not name.strip() or len(name) > 80 for name in self.fee_heads):
                raise ValueError("Provide up to twenty named fee heads.")
            if len({key.strip() for key in self.fee_heads}) != len(self.fee_heads):
                raise ValueError("Fee head names must be distinct.")
            if sum(self.fee_heads.values()) != self.total_fee:
                raise ValueError("Fee heads must add up to the total.")
        return self


@router.put("/fees")
def save_fee(request: FeeRequest, admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    student, semester = student_term(request, db)
    db.query(Student.id).filter_by(id=student.id).with_for_update().one()
    fee = db.query(Fee).filter_by(student_id=student.id, semester_id=semester.id).with_for_update().first()
    if not fee:
        fee = Fee(student_id=student.id, semester_id=semester.id, amount_paid=Decimal("0"))
        db.add(fee)
    if request.total_fee < fee.amount_paid or (request.amount_paid is not None and request.amount_paid < fee.amount_paid):
        raise HTTPException(409, "The statement cannot reduce money already collected.")
    fee.total_fee = request.total_fee
    if request.fee_heads is not None or not fee.fee_heads or sum(Decimal(value) for value in fee.fee_heads.values()) != fee.total_fee:
        heads = request.fee_heads or {"Tuition and academic fees": request.total_fee}
        fee.fee_heads = {name.strip(): str(amount) for name, amount in heads.items()}
    fee.payment_status = FeeStatus.PAID if fee.amount_paid == fee.total_fee else (
        FeeStatus.PARTIAL if fee.amount_paid else FeeStatus.PENDING
    )
    db.flush()
    # Accept existing clients' cumulative amounts and record only their unpaid increment.
    if request.amount_paid is not None and request.amount_paid > fee.amount_paid:
        collect_payment(db, fee, request.amount_paid - fee.amount_paid, f"STATEMENT-{fee.id}-{request.amount_paid:.2f}",
                        "OFFLINE", admin.id)
    audit(db, admin.id, "FEE_STATEMENT", "fee", fee.id, total=str(fee.total_fee))
    db.commit()
    return {"message": "Fee statement saved.", "id": fee.id}


class PaymentRequest(BaseModel):
    fee_id: int = Field(gt=0)
    amount: Money = Field(gt=0)
    reference: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[A-Za-z0-9][A-Za-z0-9./_-]{2,79}$")]
    mode: Literal["CASH", "UPI", "CARD", "BANK_TRANSFER", "CHEQUE"]


@router.post("/payments", status_code=201)
def post_payment(request: PaymentRequest, admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    fee = db.query(Fee).filter_by(id=request.fee_id).with_for_update().first()
    if not fee:
        raise HTTPException(404, "Fee statement not found.")
    try:
        payment = collect_payment(db, fee, request.amount, request.reference, request.mode, admin.id)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "This payment reference has already been used.")
    return {"id": payment.id, "receipt_number": payment.receipt_number, "message": "Payment recorded."}


@router.get("/fees")
def list_statements(search: str = Query("", max_length=100), page: int = Query(1, ge=1),
                    limit: int = Query(30, ge=1, le=100), db: Session = Depends(get_db)):
    query = db.query(Fee, Student, Semester).join(Student, Student.id == Fee.student_id).join(Semester, Semester.id == Fee.semester_id)
    if search:
        query = query.filter(or_(Student.enrollment_number.icontains(search, autoescape=True),
                                 Student.full_name.icontains(search, autoescape=True)))
    rows = query.order_by(Fee.id.desc()).offset((page - 1) * limit).limit(limit).all()
    payment_rows = db.query(FeePayment).filter(FeePayment.fee_id.in_([fee.id for fee, _, _ in rows])).order_by(FeePayment.id.desc()).all()
    payments = {}
    for payment in payment_rows:
        payments.setdefault(payment.fee_id, []).append({"id": payment.id, "receipt": payment.receipt_number,
                                                       "amount": payment.amount, "mode": payment.mode})
    return {"total": query.count(), "items": [
        {"id": fee.id, "student": student.full_name, "usn": student.enrollment_number,
         "term": f"Semester {semester.semester_number} ({semester.academic_year})", "total": fee.total_fee,
         "paid": fee.amount_paid, "balance": fee.total_fee - fee.amount_paid, "payments": payments.get(fee.id, [])}
        for fee, student, semester in rows
    ]}


@router.get("/audit")
def list_audit(search: str = Query("", max_length=100), page: int = Query(1, ge=1),
               limit: int = Query(30, ge=1, le=100), db: Session = Depends(get_db)):
    query = db.query(AuditLog, User.username).join(User, User.id == AuditLog.actor_id)
    if search:
        query = query.filter(or_(User.username.icontains(search, autoescape=True),
                                 AuditLog.action.icontains(search, autoescape=True)))
    rows = query.order_by(AuditLog.id.desc()).offset((page - 1) * limit).limit(limit)
    return {"total": query.count(), "items": [{"id": entry.id, "actor": username, "action": entry.action,
             "target": f"{entry.target_type} #{entry.target_id}", "created_at": entry.created_at}
             for entry, username in rows]}


@router.get("/students")
def list_students(search: str = Query("", max_length=100), page: int = Query(1, ge=1),
                  limit: int = Query(30, ge=1, le=100), db: Session = Depends(get_db)):
    query = db.query(Student, User.is_active).join(User)
    if search:
        query = query.filter(or_(Student.enrollment_number.icontains(search, autoescape=True),
                                 Student.full_name.icontains(search, autoescape=True)))
    rows = query.order_by(Student.enrollment_number).offset((page - 1) * limit).limit(limit)
    return {"total": query.count(), "items": [{"id": student.id, "user_id": student.user_id,
             "name": student.full_name, "usn": student.enrollment_number, "branch": student.branch,
             "semester": student.current_semester, "section": student.section, "active": active}
             for student, active in rows]}


def csv_response(filename, headers, rows):
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(headers)
    for row in rows:
        writer.writerow("'" + value if isinstance(value, str) and value.lstrip()[:1] in {"=", "+", "-", "@"} else value
                        for value in row)
    return Response(output.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@router.get("/directory.csv")
def export_directory(db: Session = Depends(get_db)):
    rows = db.query(Student.enrollment_number, Student.full_name, Student.branch, Student.current_semester, Student.section)
    return csv_response("student-directory.csv", ("USN", "Name", "Branch", "Semester", "Section"),
                        rows.order_by(Student.enrollment_number).yield_per(500))


@router.get("/fees.csv")
def export_payments(db: Session = Depends(get_db)):
    rows = db.query(FeePayment.receipt_number, Student.enrollment_number, FeePayment.paid_on, FeePayment.mode,
                    FeePayment.amount, FeePayment.balance).join(Fee, Fee.id == FeePayment.fee_id).join(Student)
    return csv_response("fee-payments.csv", ("Receipt", "USN", "Date", "Mode", "Amount", "Balance"),
                        rows.order_by(FeePayment.id).yield_per(500))


@router.get("/audit.csv")
def export_audit(db: Session = Depends(get_db)):
    rows = db.query(AuditLog.created_at, User.username, AuditLog.action, AuditLog.target_type, AuditLog.target_id).join(User)
    return csv_response("audit-log.csv", ("Timestamp", "Actor", "Action", "Target type", "Target ID"),
                        rows.order_by(AuditLog.id).yield_per(500))
