import hashlib, secrets
from datetime import datetime, timedelta
from fastapi import HTTPException
from app.models.academic import Portal
from app.models.services import SessionRecord
from app.core.security import create_access_token
from app.core.config import settings
from app.core.campus import office

PORTALS = {
    "student": "STUDENT",
    "admin": "ADMIN",
    "faculty": "FACULTY",
    "hod": "HOD",
    "superadmin": "SUPER_ADMIN",
    "examination": "EXAM_CELL",
}


def permitted(db, user):
    return {user.role.value, office(db, user)}


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def issue(response, account, session, grant):
    ttl = min(settings.ACCESS_TOKEN_EXPIRE_MINUTES, 15)
    key = secrets.token_urlsafe(40)
    from app.core.security import password_version

    grant.refresh = digest(key + password_version(account.password_hash))
    token = create_access_token(
        account.username,
        account.role.value,
        account.password_hash,
        timedelta(minutes=ttl),
        session.token_id,
    )
    for name, value, age in [
        ("campus_session", token, ttl * 60),
        (
            "campus_refresh",
            session.token_id + "." + key,
            max(1, int((session.expires - datetime.utcnow()).total_seconds())),
        ),
    ]:
        response.set_cookie(
            name,
            value,
            max_age=age,
            secure=settings.APP_ENV == "production",
            httponly=True,
            samesite="strict",
            path="/api",
        )


def check_scope(request, scope):
    path = request.url.path.split("/api/v1/")[-1]
    if path.startswith(
        (
            "auth/",
            "services/sessions",
            "exams/notifications",
            "exams/read",
            "messages",
            "forum",
            "portals/",
        )
    ):
        return
    allowed = {
        "SUPER_ADMIN": ("services/office", "services/insights"),
        "HOD": (
            "services/insights",
            "services/requests",
            "services/desk",
            "services/documents",
            "services/verify-card",
            "exams/approve/",
            "exams/classes",
            "exams/sheet/",
            "academic/",
        ),
        "EXAM_CELL": (
            "exams/",
            "services/requests",
            "services/desk",
            "services/documents",
            "services/verify-card",
            "services/activities",
            "academic/review",
        ),
    }
    if scope in allowed and not path.startswith(allowed[scope]):
        raise HTTPException(403, "Switch to an authorized workspace for this action")
    if scope == "ADMIN" and path.startswith(
        ("faculty-portal/attendance", "faculty-portal/marks")
    ):
        raise HTTPException(403, "Teaching workspace required")
