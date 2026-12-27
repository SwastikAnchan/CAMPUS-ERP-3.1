"""Grant a trusted existing administrator the first Super Administrator office."""

import argparse
from app.db.database import SessionLocal, serialize_writes
from app.models.services import Office, SessionRecord
from app.models.all_models import User
from app.utils.enums import UserRole
from app.core.audit import audit

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("username")
    args = parser.parse_args()
    with SessionLocal() as db:
        serialize_writes(db, "accounts")
        account = (
            db.query(User)
            .filter_by(username=args.username, role=UserRole.ADMIN, is_active=True)
            .one_or_none()
        )
        if not account:
            raise SystemExit("Choose an active administrator.")
        db.merge(Office(user_id=account.id, name="SUPER_ADMIN"))
        db.query(SessionRecord).filter_by(user_id=account.id).update({"revoked": True})
        audit(db, account.id, "OFFICE_BOOTSTRAP", "user", account.id)
        db.commit()
        print("Super Administrator access enabled. Sign in again.")
