from datetime import date

from sqlalchemy import inspect

from app.api.routes import application_access
from app.core import email_delivery
from app.models.all_models import EmailLog, StudentApplication, User
from test_all_endpoints import CAPTCHA_ANSWER, PASSWORD, assert_status, campus, login
from migrate_final_review import changes, upgrade


BROWSER = {"X-Campus-Request": "browser"}


def challenge(client):
    return {
        "captcha_id": assert_status(client.get("auth/captcha"), 200)["captcha_id"],
        "captcha_solution": CAPTCHA_ANSWER,
    }


def fields(name, suffix):
    return {
        "full_name": name, "date_of_birth": "2005-05-01", "gender": "Prefer not to say",
        "phone": f"9876543{suffix}", "email": f"applicant{suffix}@example.edu",
        "address": "Campus Street, Nitte", "guardian_name": "Demo Guardian",
        "guardian_phone": "9876543999", "blood_group": "O+", "usn": f"4NM26CS{suffix}",
        "branch": "CSE", "semester": 4, "section": "E", "admission_year": date.today().year - 2,
        "admission_type": "REGULAR", "previous_qualification": "PUC",
    }


def apply(client, data):
    assert_status(client.post("auth/register", json={**data, "password": PASSWORD, **challenge(client)}), 202)


def sign_in(client, identifier, credential=PASSWORD, recovery=False, expected=200):
    return assert_status(client.post("auth/application/login", headers=BROWSER, json={
        "identifier": identifier, "credential": credential, "recovery": recovery, **challenge(client),
    }), expected)


def test_rejected_application_is_corrected_in_place(campus):
    admin = login(campus, "root-admin")
    first, second = fields("First Applicant", "201"), fields("Second Applicant", "202")
    apply(campus, first)
    apply(campus, second)
    pending = assert_status(campus.get("auth/applications", headers=admin), 200)
    application_id = next(item["id"] for item in pending["items"] if item["usn"] == first["usn"])
    path = f"auth/applications/{application_id}"
    assert_status(campus.patch(path, headers=admin, json={"status": "REJECTED", "reason": "  "}), 422)
    assert_status(campus.patch(path, headers=admin, json={"status": "REJECTED", "reason": "Verify your USN."}), 200)
    assert_status(campus.get("auth/application/me", headers=admin), 401)
    assert_status(campus.patch("auth/application/me", headers=BROWSER, json=first), 401)

    another = sign_in(campus, second["email"])
    assert another["id"] != application_id and "form" not in another
    assert_status(campus.patch("auth/application/me", headers=BROWSER, json=first), 409)

    rejected = sign_in(campus, first["email"])
    assert rejected["id"] == application_id
    assert rejected["reason"] == "Verify your USN."
    assert rejected["form"]["usn"] == first["usn"]
    assert rejected["form"]["guardian_email"] is None
    assert_status(campus.get("auth/me"), 401)
    assert_status(campus.get("attendance/summary"), 401)
    assert_status(campus.patch("auth/application/me", json=first), 403)
    for forbidden in ("role", "status", "id"):
        assert_status(campus.patch("auth/application/me", headers=BROWSER,
                                   json={**first, forbidden: "ADMIN"}), 422)
    assert_status(campus.patch("auth/application/me", headers=BROWSER,
                               json={**first, "usn": second["usn"]}), 409)

    old_cookie = campus.cookies.get(application_access.COOKIE)
    corrected = {**first, "usn": "4NM26CS203", "section": "C", "full_name": "Corrected Applicant"}
    resubmitted = assert_status(campus.patch("auth/application/me", headers=BROWSER, json=corrected), 200)
    assert resubmitted["id"] == application_id and resubmitted["status"] == "PENDING"
    assert resubmitted["reason"] is None
    assert_status(campus.patch("auth/application/me", headers=BROWSER, json=corrected), 409)
    with email_delivery.SessionLocal() as db:
        assert db.query(StudentApplication).count() == 2
        assert not db.query(User).filter_by(email=first["email"]).first()
        entry = db.get(StudentApplication, application_id)
        assert entry.resubmission_count == 1 and entry.resubmitted_at is not None
        assert entry.password_hash and entry.password_hash != PASSWORD
    assert old_cookie != campus.cookies.get(application_access.COOKIE)
    assert_status(campus.get("auth/application/me", headers={
        "Cookie": f"{application_access.COOKIE}={old_cookie}",
    }), 401)
    pending = assert_status(campus.get("auth/applications", headers=admin), 200)["items"]
    resubmitted_item = next(item for item in pending if item["id"] == application_id)
    assert resubmitted_item["resubmission_count"] == 1
    assert_status(campus.patch(path, headers=admin, json={
        "status": "APPROVED", "expected_resubmissions": 0,
    }), 409)
    assert_status(campus.patch(path, headers=admin, json={
        "status": "APPROVED", "expected_resubmissions": 1,
    }), 200)
    assert assert_status(campus.get("auth/application/me"), 200)["status"] == "APPROVED"
    student = login(campus, corrected["usn"])
    me = assert_status(campus.get("auth/me", headers=student), 200)
    assert me["full_name"] == "Corrected Applicant" and me["section"] == "C"
    with email_delivery.SessionLocal() as db:
        keys = {row.dedupe_key for row in db.query(EmailLog).all()}
        assert {f"application:{application_id}:decision", f"application:{application_id}:decision:1"} <= keys
        assert db.get(StudentApplication, application_id).password_hash == ""


def test_legacy_rejection_recovery_is_one_use(campus, monkeypatch):
    data = fields("Legacy Applicant", "205")
    apply(campus, data)
    with email_delivery.SessionLocal() as db:
        entry = db.query(StudentApplication).filter_by(email=data["email"]).one()
        entry.status, entry.reason, entry.password_hash = "REJECTED", "Verify your name.", ""
        db.commit()

    outbox = []
    monkeypatch.setattr(application_access, "send_recovery", lambda *args: outbox.append(args))
    assert_status(campus.post("auth/application/recovery", headers=BROWSER, json={
        "email": data["email"], "usn": data["usn"], **challenge(campus),
    }), 202)
    recipient, code = outbox[0]
    assert recipient == data["email"]
    sign_in(campus, data["usn"], expected=401)
    info = sign_in(campus, data["email"], code, recovery=True)
    assert info["password_required"]
    assert_status(campus.patch("auth/application/me", headers=BROWSER, json=data), 422)
    sign_in(campus, data["email"], code, recovery=True, expected=401)
    assert_status(campus.patch("auth/application/me", headers=BROWSER, json={**data, "password": PASSWORD}), 200)
    assert_status(campus.post("auth/application/logout", headers=BROWSER), 204)
    assert_status(campus.get("auth/application/me"), 401)
    assert sign_in(campus, data["usn"])["status"] == "PENDING"


def test_additive_application_migration_preserves_rows(campus):
    engine = email_delivery.SessionLocal.kw["bind"]
    with engine.begin() as conn:
        if conn.dialect.name == "mysql":
            conn.exec_driver_sql("DROP INDEX ix_application_review_queue ON student_applications")
        else:
            conn.exec_driver_sql("DROP INDEX ix_application_review_queue")
        for column in ("resubmission_count", "resubmitted_at", "access_failures", "access_locked_until",
                       "recovery_digest", "recovery_expires_at"):
            conn.exec_driver_sql(f"ALTER TABLE student_applications DROP COLUMN {column}")
        conn.exec_driver_sql(
            "INSERT INTO student_applications (id,email,usn,full_name,password_hash,details,status,reason,submitted_at)"
            " VALUES (101,'stored@example.edu','LEGACY','Legacy','', '{}','REJECTED','Please correct the USN','2025-01-01')"
        )
        upgrade(conn)
        upgrade(conn)
        assert changes(conn) == ([], False)
        assert inspect(conn).has_table("student_applications")
        assert conn.exec_driver_sql(
            "SELECT status, reason, resubmission_count FROM student_applications WHERE id=101"
        ).one() == ("REJECTED", "Please correct the USN", 0)
