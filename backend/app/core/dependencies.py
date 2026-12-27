from datetime import datetime
from hmac import compare_digest
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from app.db.database import get_db
from app.core.security import decode_access_token, password_version
from app.models.all_models import User, Student
from app.utils.enums import UserRole

from fastapi import Request

bearer = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)


def oauth2_scheme(request: Request, header: str | None = Depends(bearer)):
    if header:
        return header
    cookie = request.cookies.get("campus_session")
    if not cookie:
        raise HTTPException(401, "Sign in required")
    if (
        request.method not in ("GET", "HEAD", "OPTIONS")
        and request.headers.get("X-Campus-Request") != "browser"
    ):
        raise HTTPException(403, "Missing request verification")
    return cookie


def get_current_user(
    request: Request, token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    payload = decode_access_token(token)
    if not payload:
        raise credentials_exception

    username: str = payload.get("sub")
    if username is None:
        raise credentials_exception

    user = db.query(User).filter(User.username == username).first()
    token_version = payload.get("pv")
    if (
        user is None
        or not user.is_active
        or payload.get("role") != user.role.value
        or not isinstance(token_version, str)
        or not compare_digest(token_version, password_version(user.password_hash))
    ):
        raise credentials_exception
    if payload.get("jti"):
        from app.models.services import SessionRecord

        record = db.get(SessionRecord, payload["jti"])
        if not record or record.revoked or record.expires <= datetime.utcnow() or record.user_id != user.id:
            raise credentials_exception
    from app.core.portals import Portal, permitted, check_scope

    grant = db.get(Portal, payload["jti"]) if payload.get("jti") else None
    scope = grant.scope if grant else user.role.value
    if scope not in permitted(db, user):
        raise credentials_exception
    user.active_office = scope
    check_scope(request, scope)
    return user


def get_current_student(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> Student:
    if user.role != UserRole.STUDENT:
        raise HTTPException(status_code=403, detail="Student account required.")
    student = db.query(Student).filter_by(user_id=user.id).first()
    if student is None:
        raise HTTPException(
            status_code=404,
            detail="Student profile not found. Contact campus administration.",
        )
    return student


def require_role(allowed_roles: list[UserRole]):
    def role_checker(current_user: User = Depends(get_current_user)):
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"User role '{current_user.role.value}' is not authorized to access this resource",
            )
        return current_user

    return role_checker
