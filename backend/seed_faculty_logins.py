"""Activate imported NMAMIT faculty on a local database and export their demo logins."""

import argparse
import csv
import re
import unicodedata
from pathlib import Path
from secrets import token_urlsafe

from sqlalchemy import or_

from app.core.config import settings
from app.core.security import get_password_hash
from app.db.database import SessionLocal, engine, serialize_writes
from app.models.all_models import EmailLog, Faculty, PasswordResetCode, User
from app.models.nmam_cse import NMAMCSEFacultyProfile
from app.utils.enums import UserRole

DOMAIN = "nmamit.example"


def faculty_rows(db):
    profiles = db.query(NMAMCSEFacultyProfile).order_by(NMAMCSEFacultyProfile.site_id).all()
    if not profiles:
        raise ValueError("Run python seed_nmam_cse.py first.")
    used = set()
    for profile in profiles:
        faculty = db.get(Faculty, profile.faculty_id) if profile.faculty_id else None
        if not faculty or faculty.user.role != UserRole.FACULTY:
            raise ValueError(f"{profile.site_id} has no linked faculty account. Check the CSE import report.")
        if faculty.employee_id != "NMAM-" + profile.site_id or faculty.user.username.lower() != faculty.employee_id.lower():
            raise ValueError(f"{profile.site_id} links to a separately managed account. No changes committed.")
        name = re.sub(r"^(?:dr|mrs|mr|ms|prof)(?:\.\s*|\s+)", "", profile.name.strip(), flags=re.I)
        ascii_name = unicodedata.normalize("NFKD", name.lower()).encode("ascii", "ignore").decode()
        alias = re.sub(r"[^a-z0-9]", "", ascii_name)[:48] or "faculty"
        if alias in used:
            alias += "-" + profile.site_id.lower()
        email = f"{alias}@{DOMAIN}"
        used.add(alias)
        account = faculty.user
        conflict = db.query(User.id).filter(
            User.id != account.id,
            or_(User.email == email, User.username == email,
                User.faculty_profile.has(Faculty.employee_id == email)),
        ).first()
        if conflict:
            raise ValueError(f"Demo address {email} is already attached to another account.")
        password = "Demo-7" + token_urlsafe(24)
        account.email = faculty.email = profile.email = email
        profile.details = {**profile.details, "email": email}
        profile.directory_only = False
        account.password_hash = get_password_hash(password)
        account.is_active = True
        account.failed_logins = 0
        account.locked_until = None
        db.query(PasswordResetCode).filter_by(user_id=account.id, is_used=False).update({"is_used": True})
        db.query(EmailLog).filter(
            EmailLog.dedupe_key == f"welcome:{account.id}",
            EmailLog.status.in_(("PENDING", "SENDING")),
        ).update({"status": "CANCELLED"})
        yield (profile.name, account.username, email, password)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("faculty_credentials.csv"))
    args = parser.parse_args()
    if (settings.APP_ENV != "development" or settings.EMAIL_TRANSPORT not in {"console", "test"}
            or engine.url.host not in {None, "localhost", "127.0.0.1", "::1"}):
        parser.error("Use a local development database with EMAIL_TRANSPORT=console or test.")

    if args.output.exists():
        parser.error("File already exists. No passwords changed. Choose a new --output filename to rotate logins.")
    created = False
    try:
        with SessionLocal() as db:
            serialize_writes(db, "accounts")
            rows = list(faculty_rows(db))
            db.flush()
            with args.output.open("x", encoding="utf-8-sig", newline="") as output:
                created = True
                args.output.chmod(0o600)
                writer = csv.writer(output)
                writer.writerow(("faculty_name", "username", "dummy_email", "password"))
                for name, username, email, password in rows:
                    # Protect text fields if the CSV is opened in a spreadsheet.
                    values = [name, username, email, password]
                    writer.writerow(["'" + v if v.lstrip().startswith(("=", "+", "-", "@")) else v for v in values])
            db.commit()
    except Exception:
        if created:
            args.output.unlink(missing_ok=True)
        raise
    print(f"Activated {len(rows)} faculty accounts. Credentials saved to {args.output.resolve()}.")


if __name__ == "__main__":
    main()
