"""Create an administrator or manage an existing account from a trusted terminal."""

import argparse
from getpass import getpass

from fastapi import HTTPException

from app.core.accounts import create_account
from app.core.audit import audit
from app.core.security import get_password_hash
from app.db.database import SessionLocal
from app.db.init_db import init_db
from app.models.all_models import PasswordResetCode, User
from app.schemas.auth import RegisterRequest
from app.utils.enums import UserRole


def prompt_password():
    password = getpass("New password (12–128 characters): ")
    if not 12 <= len(password) <= 128 or password != getpass("Confirm password: "):
        raise SystemExit("Passwords must match and contain 12–128 characters.")
    return password


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["create", "reset", "disable", "enable"])
    parser.add_argument("username")
    parser.add_argument("--email")
    parser.add_argument("--name")
    args = parser.parse_args()
    init_db()
    with SessionLocal() as db:
        if args.action == "create":
            if not args.email or not args.name:
                parser.error("create requires --email and --name")
            try:
                user = create_account(RegisterRequest(
                    role=UserRole.ADMIN, username=args.username, email=args.email, full_name=args.name,
                    password=prompt_password(), department="Administration", designation="Administrator",
                ), db)
            except HTTPException as error:
                raise SystemExit(error.detail)
        else:
            user = db.query(User).filter_by(username=args.username.strip().lower()).first()
            if not user:
                raise SystemExit("Account not found.")
            if args.action == "reset":
                user.password_hash = get_password_hash(prompt_password())
                db.query(PasswordResetCode).filter_by(user_id=user.id, is_used=False).update({"is_used": True})
            else:
                user.is_active = args.action == "enable"
                if args.action == "disable":
                    # Re-enabling an account must not restore sessions issued before suspension.
                    from secrets import token_urlsafe
                    user.password_hash = get_password_hash(token_urlsafe(48))
                    db.query(PasswordResetCode).filter_by(user_id=user.id, is_used=False).update({"is_used": True})
            user.failed_logins = 0
            user.locked_until = None
            audit(db, user.id, f"SERVER_{args.action.upper()}", "user", user.id, source="provision_admin")
            db.commit()
        print(f"{args.action.title()} completed for {user.username}.")


if __name__ == "__main__":
    main()
