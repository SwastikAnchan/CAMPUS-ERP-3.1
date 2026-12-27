"""Access limited to the applicant's own admission record."""

import logging
import secrets
from datetime import datetime, timedelta, timezone
from hmac import compare_digest
from smtplib import SMTPException

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response
from fastapi.security import APIKeyCookie
from jose import JWTError, jwt
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import or_
from sqlalchemy.orm import Session, defer

from app.api.routes.auth import verify_captcha_solution
from app.api.routes.student_applications import (
    ApplicationCorrection, application_payload, commit_application,
    ensure_identity_available, verified_photo,
)
from app.core.config import settings
from app.core.email_delivery import send_email
from app.core.security import get_password_hash, password_version, verify_password
from app.db.database import get_db, serialize_writes
from app.models.all_models import StudentApplication

router = APIRouter(prefix="/application")
COOKIE = "campus_application"
application_cookie = APIKeyCookie(name=COOKIE, scheme_name="ApplicationSession", auto_error=False)
AUDIENCE = "campus-admission"
SESSION_AGE = timedelta(minutes=20)
RECOVERY_AGE = timedelta(minutes=15)


class Challenge(BaseModel):
    model_config = {"extra": "forbid"}
    captcha_id: str = Field(max_length=100)
    captcha_solution: str = Field(max_length=12)


class ApplicationLogin(Challenge):
    identifier: str = Field(min_length=1, max_length=254)
    credential: str = Field(min_length=1, max_length=128)
    recovery: bool = False


class RecoveryRequest(Challenge):
    email: EmailStr = Field(max_length=254)
    usn: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9-]{3,39}$")


def check_browser(request):
    if request.headers.get("X-Campus-Request") != "browser":
        raise HTTPException(403, "Missing request verification.")


def cookie_options():
    return {
        "path": f"{settings.API_V1_STR}/auth/application",
        "secure": settings.APP_ENV == "production",
        "httponly": True,
        "samesite": "strict",
    }


def issue_session(response, entry):
    token = jwt.encode(
        {"sub": str(entry.id), "aud": AUDIENCE, "revision": entry.resubmission_count,
         "exp": datetime.now(timezone.utc) + SESSION_AGE},
        settings.SECRET_KEY, algorithm=settings.ALGORITHM,
    )
    response.set_cookie(COOKIE, token, max_age=int(SESSION_AGE.total_seconds()), **cookie_options())


def owner(token, db, *, lock=False):
    denied = HTTPException(401, "Sign in to view your application.")
    try:
        claims = jwt.decode(
            token or "", settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM], audience=AUDIENCE,
            options={"require_aud": True, "require_sub": True, "require_exp": True},
        )
        application_id = int(claims["sub"])
    except (JWTError, ValueError):
        raise denied
    query = db.query(StudentApplication).filter_by(id=application_id)
    if lock:
        query = query.with_for_update()
    else:
        query = query.options(defer(StudentApplication.photo))
    entry = query.one_or_none()
    if entry is None or claims.get("revision") != entry.resubmission_count:
        raise denied
    return entry


def details(entry):
    result = {
        "id": entry.id, "status": entry.status, "reason": entry.reason,
        "resubmitted_at": entry.resubmitted_at,
    }
    if entry.status == "REJECTED":
        result["form"] = {**entry.details, "email": entry.email, "usn": entry.usn, "full_name": entry.full_name}
        result["password_required"] = not entry.password_hash
    return result


@router.post("/login")
def login(body: ApplicationLogin, request: Request, response: Response, db: Session = Depends(get_db)):
    check_browser(request)
    verify_captcha_solution(body.captcha_id, body.captcha_solution)
    identifier = body.identifier.strip()
    entry = db.query(StudentApplication).options(defer(StudentApplication.photo)).filter(or_(
        StudentApplication.email == identifier.lower(),
        StudentApplication.usn == identifier.upper(),
    )).with_for_update().one_or_none()
    denied = HTTPException(401, "Application sign-in failed. Check your details and try again.")
    now = datetime.utcnow()
    if not entry or entry.status == "APPROVED" or (
        entry.access_locked_until and entry.access_locked_until > now
    ):
        raise denied
    if body.recovery:
        valid = (
            entry.status == "REJECTED" and entry.recovery_expires_at and entry.recovery_expires_at > now
            and entry.recovery_digest and compare_digest(
                entry.recovery_digest, password_version("admission:" + body.credential.strip())
            )
        )
    else:
        valid = bool(entry.password_hash) and verify_password(body.credential, entry.password_hash)
    if not valid:
        entry.access_failures = (0 if entry.access_locked_until else entry.access_failures) + 1
        entry.access_locked_until = now + timedelta(minutes=15) if entry.access_failures >= 5 else None
        db.commit()
        raise denied
    entry.access_failures = 0
    entry.access_locked_until = None
    if body.recovery:
        entry.recovery_digest = None
        entry.recovery_expires_at = None
    db.commit()
    issue_session(response, entry)
    return details(entry)


def send_recovery(email, code):
    try:
        send_email(email, "CampusERP application recovery", f"Your single-use CampusERP code is {code}. It expires in 15 minutes.")
    except (SMTPException, OSError, ValueError) as exc:
        logging.getLogger(__name__).warning("Application recovery mail failed (%s)", type(exc).__name__)


@router.post("/recovery", status_code=202)
def recover(body: RecoveryRequest, request: Request, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    check_browser(request)
    verify_captcha_solution(body.captcha_id, body.captcha_solution)
    entry = db.query(StudentApplication).options(defer(StudentApplication.photo)).filter_by(
        email=body.email.lower(), usn=body.usn.upper(), status="REJECTED",
    ).with_for_update().one_or_none()
    now = datetime.utcnow()
    if entry and not entry.password_hash and (
        not entry.recovery_expires_at or entry.recovery_expires_at <= now + timedelta(minutes=13)
    ):
        code = secrets.token_urlsafe(24)
        entry.recovery_digest = password_version("admission:" + code)
        entry.recovery_expires_at = now + RECOVERY_AGE
        recipient = entry.email
        db.commit()
        tasks.add_task(send_recovery, recipient, code)
    return {"message": "If the rejected application is eligible, a recovery code will be sent to its original email."}


@router.get("/me")
def status(token: str | None = Depends(application_cookie), db: Session = Depends(get_db)):
    return details(owner(token, db))


@router.patch("/me")
def resubmit(
    body: ApplicationCorrection, request: Request, response: Response,
    token: str | None = Depends(application_cookie), db: Session = Depends(get_db),
):
    check_browser(request)
    owner(token, db)
    serialize_writes(db, "accounts")
    db.expire_all()
    entry = owner(token, db, lock=True)
    if entry.status != "REJECTED":
        raise HTTPException(409, "Only rejected applications can be corrected.")
    if not entry.password_hash and not body.password:
        raise HTTPException(422, "Set a password for your student account.")
    email, usn = body.email.lower(), body.usn.upper()
    ensure_identity_available(db, email, usn, body.phone, application_id=entry.id)
    if "photo" in body.model_fields_set:
        entry.photo = verified_photo(body.photo)
    if body.password:
        entry.password_hash = get_password_hash(body.password)
    entry.email, entry.usn, entry.full_name = email, usn, body.full_name
    entry.details = application_payload(body)
    entry.status = "PENDING"
    entry.reason = entry.reviewed_at = entry.reviewed_by = None
    entry.recovery_digest = entry.recovery_expires_at = None
    entry.resubmission_count += 1
    entry.submitted_at = entry.resubmitted_at = datetime.utcnow()
    commit_application(db)
    issue_session(response, entry)
    return details(entry)


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response):
    check_browser(request)
    response.delete_cookie(COOKIE, **cookie_options())
    response.status_code = 204
    return response
