from datetime import date

from fastapi import HTTPException
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.cohorts import normalize_branch, normalize_section
from app.db.database import serialize_writes
from app.core.security import get_password_hash
from app.models.all_models import Faculty, Student, User
from app.schemas.auth import RegisterRequest
from app.utils.enums import UserRole


def create_account(request: RegisterRequest, db: Session, *, password_hash=None, commit=True, lock=True) -> User:
    if password_hash is None and not request.password:
        raise HTTPException(422, "A password of at least 12 characters is required.")
    if lock:
        serialize_writes(db, "accounts")
    campus_id = request.enrollment_number if request.role == UserRole.STUDENT else request.employee_id
    username = (campus_id or request.username or request.identifier or "").strip().lower()
    full_name = (request.full_name or "").strip()
    email = request.email.lower()
    phone = (request.phone or "").strip() or None
    if not username or not full_name:
        raise HTTPException(status_code=422, detail="Campus ID and full name are required.")

    existing = db.query(User.id).filter(or_(
        func.lower(User.username).in_([username, email]),
        func.lower(User.email).in_([username, email]),
        User.student_profile.has(func.lower(Student.enrollment_number) == username),
        User.faculty_profile.has(func.lower(Faculty.employee_id) == username),
        User.phone == phone if phone else False,
    )).first()
    if existing:
        raise HTTPException(status_code=409, detail="That campus ID, email, or phone is already in use.")

    user = User(username=username, email=email, phone=phone, role=request.role,
                password_hash=password_hash or get_password_hash(request.password), is_active=True)
    if request.role == UserRole.STUDENT:
        semester = request.semester or 1
        user.student_profile = Student(
            enrollment_number=(campus_id or username).strip(), full_name=full_name,
            email=email, phone=phone, branch=normalize_branch(request.branch or ""),
            current_semester=semester, admission_year=date.today().year - (semester - 1) // 2,
            section=normalize_section(request.section or ""),
        )
        if not user.student_profile.branch or not user.student_profile.section:
            raise HTTPException(status_code=422, detail="Student branch and section are required.")
    else:
        user.faculty_profile = Faculty(
            employee_id=(campus_id or username).strip(), full_name=full_name,
            email=email, phone=phone, department=(request.department or "").strip(),
            designation=(request.designation or "").strip(),
        )
        if not user.faculty_profile.department or not user.faculty_profile.designation:
            raise HTTPException(status_code=422, detail="Staff department and designation are required.")
    db.add(user)
    try:
        db.flush()
        if commit:
            db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="That campus ID or email is already in use.")
    return user
