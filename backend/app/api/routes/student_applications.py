import base64
import binascii
from datetime import date, datetime
from io import BytesIO
from string import ascii_uppercase
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.routes.auth import verify_captcha_solution
from app.core.accounts import create_account
from app.core.audit import audit
from app.core.cohorts import BRANCHES, normalize_branch, normalize_section, normalize_semester
from app.core.dependencies import get_current_user, require_role
from app.core.email_delivery import enqueue
from app.core.security import get_password_hash
from app.db.database import get_db, serialize_writes
from app.models.all_models import Student, StudentApplication, User
from app.schemas.auth import RegisterRequest
from app.utils.enums import UserRole

router = APIRouter()
admin_user = require_role([UserRole.ADMIN])
MAX_PHOTO_BYTES = 512 * 1024
PHONE_PATTERN = r"^\+?[1-9][0-9]{9,14}$"
ADMISSION_TYPES = ("REGULAR", "LATERAL_ENTRY", "TRANSFER", "OTHER")


class ApplicationDetails(BaseModel):
    model_config = {"str_strip_whitespace": True, "extra": "forbid"}
    full_name: str = Field(min_length=2, max_length=160)
    date_of_birth: date
    gender: Literal["Female", "Male", "Non-binary", "Other", "Prefer not to say"]
    phone: str = Field(pattern=PHONE_PATTERN)
    email: EmailStr = Field(max_length=254)
    address: str = Field(min_length=5, max_length=800)
    guardian_name: str = Field(min_length=2, max_length=160)
    guardian_phone: str = Field(pattern=PHONE_PATTERN)
    guardian_email: EmailStr | None = Field(default=None, max_length=254)
    blood_group: Literal["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-", "Unknown"]
    usn: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9-]{3,39}$")
    branch: str = Field(max_length=150)
    semester: int
    section: str = Field(max_length=25)
    admission_year: int = Field(ge=1990, le=2200)
    admission_type: Literal["REGULAR", "LATERAL_ENTRY", "TRANSFER", "OTHER"]
    previous_qualification: str = Field(min_length=2, max_length=160)
    photo: str | None = Field(default=None, max_length=700000)

    @field_validator("semester", mode="before")
    @classmethod
    def valid_semester(cls, value):
        return normalize_semester(value)

    @model_validator(mode="after")
    def validate_application(self):
        today = date.today()
        birth = self.date_of_birth
        age = today.year - birth.year - ((today.month, today.day) < (birth.month, birth.day))
        if birth.year < 1900 or age < 13:
            raise ValueError("Enter a valid date of birth for a student aged 13 or older.")
        if not self.date_of_birth.year + 13 <= self.admission_year <= today.year + 1:
            raise ValueError("Enter a valid admission year.")
        self.branch = normalize_branch(self.branch)
        self.section = normalize_section(self.section)
        return self


def application_password(value):
    if not isinstance(value, str):
        return value
    if value != value.strip():
        raise ValueError("Remove spaces at the beginning and end of the password.")
    if not (any(c.isalpha() for c in value) and any(c.isdigit() for c in value)):
        raise ValueError("Password must contain a letter and a number.")
    return value


class StudentApplicationRequest(ApplicationDetails):
    password: str = Field(min_length=12, max_length=128)
    captcha_id: str = Field(max_length=100)
    captcha_solution: str = Field(max_length=12)
    validate_password = field_validator("password", mode="before")(application_password)


class ApplicationCorrection(ApplicationDetails):
    password: str | None = Field(default=None, min_length=12, max_length=128)
    validate_password = field_validator("password", mode="before")(application_password)


def application_payload(request):
    return request.model_dump(mode="json", exclude={
        "email", "usn", "password", "full_name", "photo", "captcha_id", "captcha_solution",
    })


def ensure_identity_available(db, email, usn, phone, *, application_id=None):
    candidate = db.query(StudentApplication.id).filter(
        or_(StudentApplication.email == email, StudentApplication.usn == usn)
    )
    if application_id is not None:
        candidate = candidate.filter(StudentApplication.id != application_id)
    identifiers = (email, usn.lower())
    account_exists = db.query(User.id).filter(or_(
        func.lower(User.email).in_(identifiers), func.lower(User.username).in_(identifiers),
        User.phone == phone,
    )).first()
    student_exists = db.query(Student.id).filter(Student.enrollment_number == usn).first()
    if candidate.first() or account_exists or student_exists:
        raise HTTPException(409, "An account or application already uses this email, USN or phone.")


def commit_application(db):
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "The application could not be saved. Check whether the email or USN is in use.")


def verified_photo(encoded: str | None):
    if not encoded:
        return None
    try:
        blob = base64.b64decode(encoded, validate=True)
        if len(blob) > MAX_PHOTO_BYTES:
            raise ValueError
        with Image.open(BytesIO(blob)) as image:
            if image.format not in {"PNG", "JPEG"} or image.width * image.height > 4_000_000:
                raise ValueError
            image = ImageOps.exif_transpose(image).convert("RGB")
            image.thumbnail((720, 720))
            output = BytesIO()
            image.save(output, format="JPEG", quality=85)
            return output.getvalue()
    except (ValueError, OSError, binascii.Error, UnidentifiedImageError, Image.DecompressionBombError):
        raise HTTPException(422, "Upload a JPEG or PNG up to 512 KB and 4 megapixels.")


@router.get("/registration-options")
def registration_options():
    return {"branches": list(BRANCHES.values()), "sections": list(ascii_uppercase),
            "semesters": list(range(1, 13)), "admission_types": ADMISSION_TYPES,
            "suggested_year": date.today().year}


@router.post("/register", status_code=202)
def apply(request: StudentApplicationRequest, db: Session = Depends(get_db)):
    verify_captcha_solution(request.captcha_id, request.captcha_solution)
    email, usn = request.email.lower(), request.usn.upper()
    photo = verified_photo(request.photo)
    serialize_writes(db, "accounts")
    ensure_identity_available(db, email, usn, request.phone)
    db.add(StudentApplication(
        email=email, usn=usn, full_name=request.full_name, details=application_payload(request),
        photo=photo, password_hash=get_password_hash(request.password),
    ))
    commit_application(db)
    return {"message": "Application received. Campus administration will email you after review."}


@router.get("/applications")
def list_applications(export: bool = False, status: Literal["PENDING", "APPROVED", "REJECTED"] = "PENDING",
                      search: str = Query("", max_length=100), page: int = Query(1, ge=1),
                      limit: int = Query(20, ge=1, le=100),
                      _admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    query = db.query(StudentApplication).filter_by(status=status)
    if search:
        query = query.filter(or_(StudentApplication.full_name.icontains(search, autoescape=True),
                                 StudentApplication.usn.icontains(search, autoescape=True)))
    if export:
        from app.api.routes.campus_management import csv_response
        entries = query.with_entities(
            StudentApplication.usn, StudentApplication.full_name, StudentApplication.email,
            StudentApplication.status, StudentApplication.submitted_at, StudentApplication.resubmission_count,
        ).yield_per(250)
        return csv_response("applications.csv", ["USN", "Name", "Email", "Status", "Submitted", "Resubmissions"], entries)
    total = query.count()
    entries = query.with_entities(
        StudentApplication.id, StudentApplication.email, StudentApplication.usn, StudentApplication.full_name,
        StudentApplication.details, StudentApplication.status, StudentApplication.reason,
        StudentApplication.photo.is_not(None).label("has_photo"), StudentApplication.submitted_at,
        StudentApplication.resubmission_count, StudentApplication.resubmitted_at,
    ).order_by(StudentApplication.submitted_at.desc(), StudentApplication.id.desc()).offset((page - 1) * limit).limit(limit)
    return {"total": total, "items": [dict(item._mapping) for item in entries]}


class Decision(BaseModel):
    model_config = {"str_strip_whitespace": True, "extra": "forbid"}
    status: Literal["APPROVED", "REJECTED"]
    reason: str = Field(default="", max_length=600)
    expected_resubmissions: int | None = Field(default=None, ge=0)


@router.patch("/applications/{application_id}")
def review(application_id: int, decision: Decision, admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    serialize_writes(db, "accounts")
    entry = db.get(StudentApplication, application_id)
    if not entry:
        raise HTTPException(404, "Application not found.")
    if entry.status != "PENDING":
        raise HTTPException(409, "This application already has a decision.")
    if decision.expected_resubmissions is not None and decision.expected_resubmissions != entry.resubmission_count:
        raise HTTPException(409, "This application has changed. Reload it before recording a decision.")
    details = entry.details
    if decision.status == "APPROVED":
        if not entry.password_hash:
            raise HTTPException(409, "The applicant must set a password before approval.")
        user = create_account(RegisterRequest(
            email=entry.email, enrollment_number=entry.usn, full_name=entry.full_name, phone=details["phone"],
            branch=details["branch"], semester=details["semester"], section=details["section"],
        ), db, password_hash=entry.password_hash, commit=False, lock=False)
        entry.password_hash = ""
        student = user.student_profile
        student.date_of_birth = date.fromisoformat(details["date_of_birth"])
        for field in ("gender", "address", "guardian_name", "guardian_phone", "guardian_email", "blood_group",
                      "admission_type", "previous_qualification", "admission_year"):
            setattr(student, field, details.get(field))
        student.photo = entry.photo
        entry.student_id = student.id
        message = "Your student application was approved. Sign in to CampusERP using your USN or email."
    else:
        if not decision.reason.strip():
            raise HTTPException(422, "Enter a reason for rejection.")
        message = f"Your CampusERP student application was rejected. Reason: {decision.reason.strip()}"
    entry.status = decision.status
    entry.reason = decision.reason.strip() or None
    entry.reviewed_at = datetime.utcnow()
    entry.reviewed_by = admin.id
    entry.recovery_digest = None
    entry.recovery_expires_at = None
    key = f"application:{entry.id}:decision"
    if entry.resubmission_count:
        key += f":{entry.resubmission_count}"
    enqueue(db, key, entry.email, "CampusERP registration decision", message)
    audit(db, admin.id, "REGISTRATION_REVIEW", "application", entry.id, status=entry.status)
    db.commit()
    return {"message": "Decision recorded. Email queued."}


@router.get("/applications/{application_id}/photo")
def application_photo(application_id: int, _admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    entry = db.get(StudentApplication, application_id)
    if not entry or not entry.photo:
        raise HTTPException(404, "Photo not found.")
    return Response(entry.photo, media_type="image/jpeg", headers={"Cache-Control": "no-store"})
