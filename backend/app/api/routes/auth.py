import hashlib
import logging
import secrets
import smtplib
from threading import Lock
from time import monotonic
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session
from app.db.database import get_db
from app.core.security import verify_password, get_password_hash, create_access_token
from app.models.all_models import User, Student, Faculty, PasswordResetCode
from app.schemas.auth import (
    LoginRequest,
    RegisterRequest,
    Token,
    UserResponse,
    CaptchaResponse,
    ForgotPasswordRequest,
    VerifyResetCodeRequest,
    ResetPasswordRequest,
    ChangePasswordRequest,
)
from app.core.config import settings
from app.core.email_delivery import send_email
from app.core.audit import audit
from app.core.dependencies import get_current_user
from app.utils.captcha import generate_captcha_challenge
from app.utils.enums import UserRole

router = APIRouter()

captcha_store = {}
captcha_lock = Lock()
logger = logging.getLogger(__name__)


@router.get("/captcha", response_model=CaptchaResponse)
def get_captcha():
    captcha_id, answer, image = generate_captcha_challenge()
    now = monotonic()
    with captcha_lock:
        for expired_id, (_, expiry) in list(captcha_store.items()):
            if expiry > now:
                break
            del captcha_store[expired_id]
        if len(captcha_store) >= 3000:
            raise HTTPException(
                status_code=429, detail="Too many active challenges. Try again shortly."
            )
        captcha_store[captcha_id] = (answer, now + 300)
    return {"captcha_id": captcha_id, "captcha_image": image}


def verify_captcha_solution(captcha_id: str, solution: str):
    with captcha_lock:
        challenge = captcha_store.pop(captcha_id, None)
    if (
        not challenge
        or challenge[1] <= monotonic()
        or solution.strip().upper() != challenge[0]
    ):
        raise HTTPException(
            status_code=400,
            detail="Invalid or expired verification challenge. Refresh it and try again.",
        )


from fastapi import Response, Request as HTTPRequest


@router.post("/login", response_model=Token)
@router.post("/portal/{portal}/login", response_model=Token)
def login(
    request: LoginRequest,
    response: Response,
    http: HTTPRequest,
    db: Session = Depends(get_db),
):
    verify_captcha_solution(request.captcha_id, request.captcha_solution)
    identifier = (request.identifier or request.username or "").strip().lower()
    if not identifier:
        raise HTTPException(
            status_code=400, detail="Enter your campus username or email."
        )
    users = (
        db.query(User)
        .filter(
            or_(
                func.lower(User.username) == identifier,
                func.lower(User.email) == identifier,
                User.phone == identifier,
                User.student_profile.has(
                    or_(
                        func.lower(Student.enrollment_number) == identifier,
                        func.lower(Student.college_id) == identifier,
                    )
                ),
                User.faculty_profile.has(func.lower(Faculty.employee_id) == identifier),
            )
        )
        .limit(2)
        .with_for_update()
        .all()
    )
    user = users[0] if len(users) == 1 else None
    now = datetime.utcnow()
    if not user:
        raise HTTPException(status_code=401, detail="Incorrect sign-in credentials.")
    password_ok = verify_password(request.password, user.password_hash)
    if not user.is_active:
        raise HTTPException(
            status_code=403 if password_ok else 401,
            detail="Account disabled. Contact the administrator."
            if password_ok
            else "Incorrect sign-in credentials.",
        )
    if user.locked_until and user.locked_until > now:
        raise HTTPException(
            status_code=423 if password_ok else 401,
            detail="Account temporarily locked. Try again later or reset your password."
            if password_ok
            else "Incorrect sign-in credentials.",
        )
    otp_key = settings.ADMIN_TOTP.get(user.username)
    if otp_key and password_ok:
        import pyotp
        from time import time
        from app.models.services import OTPUse

        previous = db.get(OTPUse, user.id)
        counter = int(time() // 30)
        if not request.otp:
            raise HTTPException(
                403, "Enter your authenticator code and the new verification challenge."
            )
        password_ok = pyotp.TOTP(otp_key).verify(request.otp) and (
            not previous or previous.counter < counter
        )
        if password_ok:
            db.merge(OTPUse(user_id=user.id, counter=counter))
    if not password_ok:
        user.failed_logins = (0 if user.locked_until else user.failed_logins) + 1
        user.locked_until = (
            now + timedelta(minutes=15) if user.failed_logins >= 5 else None
        )
        db.commit()
        raise HTTPException(status_code=401, detail="Incorrect sign-in credentials.")
    from app.core.portals import PORTALS, Portal, issue, permitted

    scope = PORTALS.get(http.path_params.get("portal", "student"))
    if scope not in permitted(db, user):
        raise HTTPException(403, "This account cannot sign in to this portal.")
    user.failed_logins = 0
    user.locked_until = None
    if not user.password_hash.startswith("$argon2"):
        user.password_hash = get_password_hash(request.password)

    # Resolve full name & detailed account labels
    full_name = user.username
    account_label = user.role.value.title()
    identifier = user.username
    college_id = None
    roll_number = None
    branch = None
    section = None
    semester = None
    year = None
    phone = user.phone

    if user.role == UserRole.STUDENT:
        st = db.query(Student).filter(Student.user_id == user.id).first()
        if st:
            full_name = st.full_name
            identifier = st.enrollment_number
            roll_number = st.enrollment_number
            college_id = st.college_id or f"NMAM{st.admission_year % 100}{st.id:04d}"
            branch = st.branch
            section = st.section
            semester = st.current_semester
            year = (st.current_semester + 1) // 2
            phone = st.phone or phone
            branch_short = "CSE" if "computer" in st.branch.lower() else st.branch
            account_label = f"Student • {branch_short} (Year {year})"
    elif user.role == UserRole.FACULTY:
        fac = db.query(Faculty).filter(Faculty.user_id == user.id).first()
        if fac:
            full_name = fac.full_name
            identifier = fac.employee_id
            phone = fac.phone or phone
            account_label = (
                f"{fac.designation or 'Faculty'} • {fac.department or 'Dept of CSE'}"
            )
    elif user.role == UserRole.ADMIN:
        fac = db.query(Faculty).filter(Faculty.user_id == user.id).first()
        if fac:
            full_name = fac.full_name
            identifier = fac.employee_id
            phone = fac.phone or phone
            account_label = f"{fac.designation or 'Administrator'} • {fac.department or 'Administration'}"
        else:
            full_name = "System Administrator"
            account_label = "System Administrator • Campus Head"

    from app.models.services import SessionRecord
    sid = secrets.token_hex(16)
    session = SessionRecord(
        token_id=sid,
        user_id=user.id,
        expires=datetime.utcnow()
        + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    )
    db.add(session)
    db.flush()
    grant = Portal(sid=sid, scope=scope)
    db.add(grant)
    audit(db, user.id, "LOGIN", "user", user.id, portal=scope)
    if http.headers.get("X-Campus-Request") == "browser":
        issue(response, user, session, grant)
        access_token = "cookie-" + sid
    else:
        access_token = create_access_token(
            user.username, user.role.value, user.password_hash, session_id=sid
        )
    db.commit()
    return {
        "access_token": access_token,
        "workspaces": sorted(permitted(db, user)),
        "office": scope,
        "token_type": "bearer",
        "role": user.role.value,
        "username": user.username,
        "user_id": user.id,
        "email": user.email,
        "phone": phone,
        "full_name": full_name,
        "account_label": account_label,
        "identifier": identifier,
        "college_id": college_id,
        "roll_number": roll_number,
        "branch": branch,
        "section": section,
        "semester": semester,
        "year": year,
    }


@router.get("/me", response_model=UserResponse)
def get_me(
    current_user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    full_name = current_user.username
    account_label = current_user.role.value.title()
    identifier = current_user.username
    college_id = None
    roll_number = None
    branch = None
    section = None
    semester = None
    year = None
    phone = current_user.phone

    if current_user.role == UserRole.STUDENT:
        st = db.query(Student).filter(Student.user_id == current_user.id).first()
        if st:
            full_name = st.full_name
            identifier = st.enrollment_number
            roll_number = st.enrollment_number
            college_id = st.college_id or f"NMAM{st.admission_year % 100}{st.id:04d}"
            branch = st.branch
            section = st.section
            semester = st.current_semester
            year = (st.current_semester + 1) // 2
            phone = st.phone or phone
            branch_short = (
                "CSE" if "computer" in (st.branch or "").lower() else st.branch
            )
            account_label = f"Student • {branch_short} (Year {year})"
    elif current_user.role == UserRole.FACULTY:
        fac = db.query(Faculty).filter(Faculty.user_id == current_user.id).first()
        if fac:
            full_name = fac.full_name
            identifier = fac.employee_id
            phone = fac.phone or phone
            account_label = (
                f"{fac.designation or 'Faculty'} • {fac.department or 'Dept of CSE'}"
            )
    elif current_user.role == UserRole.ADMIN:
        fac = db.query(Faculty).filter(Faculty.user_id == current_user.id).first()
        if fac:
            full_name = fac.full_name
            identifier = fac.employee_id
            phone = fac.phone or phone
            account_label = f"{fac.designation or 'Administrator'} • {fac.department or 'Administration'}"
        else:
            full_name = "System Administrator"
            account_label = "System Administrator • Campus Head"

    from app.core.campus import office
    from app.models.services import Office

    grant = db.get(Office, current_user.id)
    return UserResponse(
        workspaces=sorted(
            {current_user.role.value, grant.name if grant else current_user.role.value}
        ),
        office=office(db, current_user),
        id=current_user.id,
        username=current_user.username,
        email=current_user.email,
        phone=phone,
        role=current_user.role,
        is_active=current_user.is_active,
        full_name=full_name,
        account_label=account_label,
        identifier=identifier,
        college_id=college_id,
        roll_number=roll_number,
        branch=branch,
        section=section,
        semester=semester,
        year=year,
    )


# ---------------------------------------------------------
# PASSWORD RESET & CHANGE VIA EMAIL / PHONE
# ---------------------------------------------------------


@router.post("/forgot-password")
def forgot_password(request: ForgotPasswordRequest, db: Session = Depends(get_db)):
    verify_captcha_solution(request.captcha_id or "", request.captcha_solution or "")
    if request.channel.upper() != "EMAIL":
        raise HTTPException(
            status_code=422, detail="Password recovery uses your registered email."
        )
    if settings.EMAIL_TRANSPORT == "smtp" and (
        not settings.SMTP_HOST or not settings.SMTP_FROM
    ):
        raise HTTPException(
            status_code=503,
            detail="Email recovery is unavailable. Contact campus administration.",
        )

    destination = request.destination.strip().lower()
    result = {
        "message": "If this email is registered, a recovery code will arrive shortly."
    }
    now = datetime.utcnow()
    users = (
        db.query(User)
        .filter(func.lower(User.email) == destination, User.is_active.is_(True))
        .limit(2)
        .with_for_update()
        .all()
    )
    if len(users) != 1:
        return result
    user = users[0]
    if (
        db.query(PasswordResetCode.id)
        .filter(
            PasswordResetCode.user_id == user.id,
            PasswordResetCode.created_at > now - timedelta(minutes=2),
        )
        .first()
    ):
        return result

    code = secrets.token_hex(12)
    db.query(PasswordResetCode).filter_by(user_id=user.id, is_used=False).update(
        {"is_used": True}
    )
    entry = PasswordResetCode(
        user_id=user.id,
        code=hashlib.sha256(code.encode()).hexdigest(),
        channel="EMAIL",
        destination=destination,
        expires_at=now + timedelta(minutes=15),
    )
    db.add(entry)
    db.commit()

    try:
        send_email(
            user.email,
            "CampusERP password recovery",
            f"Your CampusERP code is {code}. It expires in 15 minutes.",
        )
    except (OSError, smtplib.SMTPException, ValueError):
        logger.warning("CampusERP recovery email delivery failed.")
        db.delete(entry)
        db.commit()
    return result


def active_reset_entry(destination: str, code: str, db: Session):
    code = code.strip().lower()
    if len(code) != 24 or any(char not in "0123456789abcdef" for char in code):
        raise HTTPException(status_code=400, detail="Invalid or expired recovery code.")
    entry = (
        db.query(PasswordResetCode)
        .join(User)
        .filter(
            func.lower(User.email) == destination.strip().lower(),
            PasswordResetCode.destination == destination.strip().lower(),
            PasswordResetCode.code == hashlib.sha256(code.encode()).hexdigest(),
            PasswordResetCode.is_used.is_(False),
            PasswordResetCode.expires_at > datetime.utcnow(),
            User.is_active.is_(True),
        )
        .first()
    )
    if not entry:
        raise HTTPException(status_code=400, detail="Invalid or expired recovery code.")
    return entry


@router.post("/verify-code")
def verify_reset_code(request: VerifyResetCodeRequest, db: Session = Depends(get_db)):
    active_reset_entry(request.destination, request.code, db)
    return {"valid": True}


@router.post("/reset-password")
def reset_password(request: ResetPasswordRequest, db: Session = Depends(get_db)):
    entry = active_reset_entry(request.destination, request.code, db)
    consumed = (
        db.query(PasswordResetCode)
        .filter_by(id=entry.id, is_used=False)
        .update({"is_used": True})
    )
    if not consumed:
        raise HTTPException(status_code=400, detail="Invalid or expired recovery code.")
    from app.models.services import SessionRecord

    db.query(SessionRecord).filter_by(user_id=entry.user_id).update({"revoked": True})
    entry.user.password_hash = get_password_hash(request.new_password)
    entry.user.failed_logins = 0
    entry.user.locked_until = None
    audit(db, entry.user_id, "PASSWORD_RESET", "user", entry.user_id)
    db.query(PasswordResetCode).filter_by(user_id=entry.user_id, is_used=False).update(
        {"is_used": True}
    )
    db.commit()
    return {
        "success": True,
        "message": "Password updated. Sign in with your new password.",
    }


@router.post("/change-password")
def change_password(
    request: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(request.current_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password entered is incorrect.",
        )

    from app.models.services import SessionRecord

    db.query(SessionRecord).filter_by(user_id=current_user.id).update({"revoked": True})
    current_user.password_hash = get_password_hash(request.new_password)
    audit(db, current_user.id, "PASSWORD_CHANGE", "user", current_user.id)
    db.query(PasswordResetCode).filter_by(
        user_id=current_user.id, is_used=False
    ).update({"is_used": True})
    db.commit()

    return {"success": True, "message": "Your password has been changed successfully."}


@router.get("/options")
def account_options():
    return {"student_signup": True}


@router.post("/refresh")
def refresh(http: HTTPRequest, response: Response, db: Session = Depends(get_db)):
    from app.core.portals import Portal, SessionRecord, permitted, issue, digest
    from app.core.security import password_version

    sid, _, key = http.cookies.get("campus_refresh", "").partition(".")
    if not key or http.headers.get("X-Campus-Request") != "browser":
        raise HTTPException(401, "Sign in again")
    session = db.query(SessionRecord).filter_by(token_id=sid).with_for_update().first()
    if not session or session.revoked or session.expires <= datetime.utcnow():
        raise HTTPException(401, "Session expired")
    grant = db.get(Portal, sid)
    user = db.get(User, session.user_id)
    if (
        not grant
        or not user.is_active
        or grant.scope not in permitted(db, user)
        or not secrets.compare_digest(
            grant.refresh or "", digest(key + password_version(user.password_hash))
        )
    ):
        raise HTTPException(401, "Sign in again")
    issue(response, user, session, grant)
    db.commit()
    return {"message": "Renewed"}
