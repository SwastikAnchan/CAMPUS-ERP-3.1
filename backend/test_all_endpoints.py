import os
"""Regression tests for account, campus, and academic workflows."""

from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.api.routes import academic_materials, auth, faculty_portal
from app.core.accounts import create_account
from app.core.config import settings
from app.db.database import Base, get_db, make_engine
from app.db.init_db import init_db
from app.core import email_delivery
from app.main import app, auth_windows
from app.core.pdf_reports import pdf_report
from app.schemas.auth import RegisterRequest

PASSWORD = "TemporaryCampus42!"
CAPTCHA_ANSWER = "TEST4"


@pytest.fixture
def campus(tmp_path, monkeypatch):
    mysql = os.environ.get("CAMPUSERP_TEST_DATABASE_URL")
    engine = make_engine(mysql or f"sqlite:///{tmp_path / 'test.db'}")
    if mysql and (engine.dialect.name != "mysql" or not engine.url.database.endswith("_test")):
        raise RuntimeError("Use a dedicated MySQL database ending with _test.")
    if mysql:
        Base.metadata.drop_all(engine)
    sessions = sessionmaker(bind=engine)
    init_db(engine)
    monkeypatch.setattr(email_delivery, "SessionLocal", sessions)
    monkeypatch.setattr("app.main.deliver_pending", lambda: None)
    monkeypatch.setattr(settings, "EMAIL_TRANSPORT", "test")

    def session_dependency():
        with sessions() as db:
            yield db

    monkeypatch.setattr("app.main.init_db", lambda: None)
    monkeypatch.setattr(academic_materials, "UPLOAD_DIR", tmp_path / "uploads")
    monkeypatch.setattr(faculty_portal, "UPLOAD_DIR", tmp_path / "uploads")
    real_captcha = auth.generate_captcha_challenge

    def known_test_challenge():
        key, _, image = real_captcha()
        return key, CAPTCHA_ANSWER, image

    monkeypatch.setattr(auth, "generate_captcha_challenge", known_test_challenge)
    app.dependency_overrides[get_db] = session_dependency
    auth_windows.clear()
    auth.captcha_store.clear()
    with sessions() as db:
        create_account(RegisterRequest(
            username="root-admin", full_name="Campus Administrator", email="root-admin@example.edu",
            password=PASSWORD, role="ADMIN",
        ), db)
    try:
        with TestClient(app, base_url="http://testserver/api/v1/") as client:
            yield client
    finally:
        app.dependency_overrides.clear()
        if mysql:
            Base.metadata.drop_all(engine)
        engine.dispose()


def assert_status(response, status):
    assert response.status_code == status, response.text
    return response.json() if "application/json" in response.headers.get("content-type", "") else response


def login(client,username,password=PASSWORD,portal=None):
    if not portal:
        from app.models.all_models import User
        with email_delivery.SessionLocal() as db:
            account=db.query(User).filter_by(username=username).first()
            portal=account.role.value.lower() if account else 'student'
    path='auth/login' if portal=='student' else f'auth/portal/{portal}/login' 
    challenge = assert_status(client.get("auth/captcha"), 200)
    assert challenge["captcha_image"].startswith("data:image/png;base64,")
    data = assert_status(client.post(path, json={
        "identifier": username, "password": password, "captcha_id": challenge["captcha_id"],
        "captcha_solution": CAPTCHA_ANSWER,
    }), 200)
    return {"Authorization": f"Bearer {data['access_token']}"}


def provision(client, admin, username, role="STUDENT", section="A"):
    return assert_status(client.post("campus/accounts", headers=admin, json={
        "username": username, "email": f"{username}@example.edu",
        "role": role, "full_name": username.title(), "password": PASSWORD,
        "branch": "CSE", "semester": 7, "section": section, "department": "CSE",
    }), 201)


def test_role_boundaries_and_academics(campus):
    admin = login(campus, "root-admin")
    provision(campus, admin, "campus-student")
    provision(campus, admin, "campus-peer", section="B")
    provision(campus, admin, "campus-teacher", role="FACULTY")
    student = login(campus, "campus-student")
    peer = login(campus, "campus-peer")
    teacher = login(campus, "campus-teacher")
    directory = assert_status(campus.get("campus/directory", headers=admin), 200)
    students = {entry["campus_id"]: entry["id"] for entry in directory["students"]}
    assert_status(campus.get("campus/directory", headers=teacher), 403)
    assert_status(campus.get("faculty-portal/students"), 401)
    assert_status(campus.get("faculty-portal/students", headers=student), 403)
    assert_status(campus.get("fees", headers=teacher), 403)
    assert_status(campus.post("auth/register", json={
        "role": "ADMIN", "password": PASSWORD, "email": "unapproved@example.edu",
    }), 422)
    assert_status(campus.post("campus/classes", headers=admin, json={
        "faculty_id": directory["faculty"][0]["id"], "semester": 7, "academic_year": "2026-2027",
        "branch": "CSE", "section": "A", "subject_code": "CSE701", "subject_name": "Software Engineering",
        "day": "Monday", "period": 1, "start": "09:00", "end": "10:00", "room": "201",
    }), 201)
    terms = assert_status(campus.get("campus/directory", headers=admin), 200)["semesters"]
    assert len(assert_status(campus.get("timetable", headers=student), 200)) == 1
    assert assert_status(campus.get("timetable", headers=peer), 200) == []
    assignment = assert_status(campus.get("faculty-portal/classes", headers=teacher), 200)[0]
    roster = assert_status(campus.get("faculty-portal/students", headers=teacher), 200)
    assert [s["id"] for s in roster] == [students["campus-student"]]
    assert assert_status(campus.get("faculty-portal/students?section=B", headers=teacher), 200) == []

    mark = {"student_id": students["campus-student"], "subject_id": assignment["subject_id"],
            "marks": 17, "maximum_marks": 20, "assessment_type": "SESSIONAL_1"}
    assert_status(campus.post("faculty-portal/marks", headers=teacher, json=mark), 200)
    assert_status(campus.post("faculty-portal/marks", headers=teacher, json={**mark, "marks": 21}), 422)
    assert_status(campus.post("faculty-portal/marks", headers=teacher,
                              json={**mark, "student_id": students["campus-peer"]}), 403)
    assert assert_status(campus.get("marks", headers=student), 200)["marks_list"] == []
    assert assert_status(campus.get("marks", headers=peer), 200)["marks_list"] == []

    attendance = {"student_id": mark["student_id"], "subject_id": mark["subject_id"],
                  "status": "PRESENT", "date": date.today().isoformat(), "class_numbers": [1, 1]}
    assert_status(campus.post("faculty-portal/attendance", headers=teacher, json=[attendance]), 200)
    assert_status(campus.post("faculty-portal/attendance", headers=teacher, json=[attendance]), 200)
    assert assert_status(campus.get("attendance/summary", headers=student), 200)["total_classes"] == 1

    term = {"student_id": mark["student_id"], "semester_id": terms[0]["id"]}
    assert_status(campus.post("campus/registrations", headers=admin, json=term), 201)
    assert len(assert_status(campus.get("registration", headers=student), 200)) == 1
    assert_status(campus.put("campus/fees", headers=admin, json={**term, "total_fee": 100, "amount_paid": 60}), 200)
    fee = assert_status(campus.get("fees", headers=student), 200)[0]
    assert assert_status(campus.get(f"fees/{fee['id']}/receipt", headers=student), 200).content.startswith(b"%PDF")
    assert_status(campus.get(f"fees/{fee['id']}/receipt", headers=peer), 404)

    assert_status(campus.post("faculty-portal/materials/upload-file", headers=teacher,
        data={"title": "Invalid reference", "subject_code": "CSE701", "subject_name": "Software Engineering"},
        files={"file": ("invalid.pdf", b"%PDF-1.7\nInvalid data", "application/pdf")}), 415)
    upload = assert_status(campus.post("faculty-portal/materials/upload-file", headers=teacher,
        data={"title": "Test reference", "subject_code": "CSE701", "subject_name": "Software Engineering"},
        files={"file": ("reference.pdf", pdf_report("example.pdf", "Study notes", [], ["Note"], [("A reference",)]).body, "application/pdf")}), 200)
    route = f"academic-materials/{upload['id']}/download"
    assert_status(campus.get(route, headers=student), 200)
    assert_status(campus.get(route, headers=peer), 404)
    assert_status(campus.get(route), 401)
    assert assert_status(campus.get("academic-materials?section=A", headers=peer), 200) == []


def test_administration_lifecycle(campus):
    admin = login(campus, "root-admin")
    provision(campus, admin, "campus-reader")
    student = login(campus, "campus-reader")
    student_id = assert_status(campus.get("students/me", headers=student), 200)["id"]

    message = assert_status(campus.post("messages", headers=student, json={
        "receiver_username": "root-admin", "subject": "Course concern", "content": "Please follow up.",
        "is_grievance": True,
    }), 200)
    assert_status(campus.patch(f"messages/{message['id']}/read", headers=admin), 200)
    assert_status(campus.patch(f"messages/{message['id']}/grievance", headers=admin,
                              json={"status": "RESOLVED"}), 200)
    assert assert_status(campus.get("messages", headers=student), 200)[0]["grievance_status"] == "RESOLVED"

    noc = assert_status(campus.post("noc", headers=student, json={
        "application_type": "Internship", "reason": "Summer placement with a campus partner.",
    }), 200)
    assert_status(campus.patch(f"admin-portal/noc/{noc['id']}", headers=admin,
                              json={"status": "APPROVED", "remarks": "Verified."}), 200)
    assert assert_status(campus.get("noc", headers=student), 200)[0]["status"] == "APPROVED"


def test_recovery_requires_email_and_invalidates_session(campus, monkeypatch):
    admin = login(campus, "root-admin")
    sent = []

    class TestMailer:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def starttls(self, **kwargs):
            pass

        def send_message(self, message):
            sent.append(message)

    monkeypatch.setattr(settings, "EMAIL_TRANSPORT", "smtp")
    monkeypatch.setattr(settings, "SMTP_HOST", "smtp.example.edu")
    monkeypatch.setattr(settings, "SMTP_FROM", "recovery@example.edu")
    monkeypatch.setattr(auth.smtplib, "SMTP", TestMailer)
    captcha = assert_status(campus.get("auth/captcha"), 200)
    response = assert_status(campus.post("auth/forgot-password", json={
        "destination": "root-admin@example.edu", "channel": "EMAIL",
        "captcha_id": captcha["captcha_id"], "captcha_solution": CAPTCHA_ANSWER,
    }), 200)
    assert set(response) == {"message"}
    assert sent[0]["To"] == "root-admin@example.edu"
    code = sent[0].get_content().split()[4].strip(".")
    request = {"destination": "root-admin@example.edu", "code": code, "new_password": "NewCampusPassword42!"}
    assert_status(campus.post("auth/reset-password", json=request), 200)
    assert_status(campus.get("auth/me", headers=admin), 401)
    assert_status(campus.post("auth/reset-password", json=request), 400)
    login(campus, "root-admin", request["new_password"])


def test_placement_and_forum(campus):
    admin = login(campus, "root-admin")
    provision(campus, admin, "campus-candidate")
    student = login(campus, "campus-candidate")
    today = date.today()
    assert_status(campus.post("admin-portal/placements", headers=admin, json={
        "company_name": "Example Technology", "job_role": "Graduate engineer",
        "eligibility_criteria": "Engineering students", "salary_package": "Discussed at interview",
        "drive_date": (today + timedelta(days=7)).isoformat(),
        "application_deadline": (today + timedelta(days=5)).isoformat(),
    }), 200)
    drive_id = assert_status(campus.get("placements", headers=student), 200)[0]["id"]
    assert_status(campus.post(f"placements/{drive_id}/apply", headers=student), 201)
    assert_status(campus.post(f"placements/{drive_id}/apply", headers=student), 409)
    assert_status(campus.get(f"placements/{drive_id}/applications", headers=student), 403)
    entry = assert_status(campus.get(f"placements/{drive_id}/applications", headers=admin), 200)[0]
    assert_status(campus.patch(f"placements/applications/{entry['id']}", headers=admin,
                              json={"status": "SHORTLISTED"}), 200)
    assert assert_status(campus.get("placements/applications", headers=student), 200) == [
        {"drive_id": drive_id, "status": "SHORTLISTED"},
    ]

    post = assert_status(campus.post("forum", headers=student, json={
        "title": "Course materials", "content": "Where are the notes?",
    }), 200)
    assert_status(campus.post(f"forum/{post['id']}/comments", headers=admin,
                              json={"content": "The class materials page."}), 201)
    assert assert_status(campus.get("forum", headers=student), 200)[0]["comments"][0]["content"] == (
        "The class materials page."
    )


def test_attendance_shows_current_semester_before_it_is_scheduled(campus):
    admin = login(campus, "root-admin")
    assert_status(campus.post("campus/accounts", headers=admin, json={
        "username": "semester-five",
        "email": "semester-five@example.edu",
        "full_name": "Current Student",
        "password": PASSWORD,
        "branch": "CSE",
        "semester": 5,
        "section": "E",
    }), 201)
    provision(campus, admin, "campus-teacher", role="FACULTY")
    student = login(campus, "semester-five")
    directory = assert_status(campus.get("campus/directory", headers=admin), 200)
    assert_status(campus.post("campus/classes", headers=admin, json={
        "faculty_id": directory["faculty"][0]["id"], "semester": 4, "academic_year": "2026-2027",
        "branch": "CSE", "section": "E", "subject_code": "CSE401", "subject_name": "Networks",
        "day": "Monday", "period": 1, "start": "09:00", "end": "10:00", "room": "201",
    }), 201)

    terms = assert_status(campus.get("attendance/semesters", headers=student), 200)
    assert [entry["semester_number"] for entry in terms] == [4, 5]
    assert next(entry for entry in terms if entry["is_current"]) == {
        "semester_number": 5, "academic_year": None, "is_current": True,
        "overall_percentage": 0.0, "total_classes": 0, "present_classes": 0, "absent_classes": 0,
    }
    summary = assert_status(campus.get("attendance/summary?semester=5", headers=student), 200)
    assert summary["subjects"] == []
    assert summary["total_classes"] == 0
    assert assert_status(campus.get("attendance/day-wise?semester=5", headers=student), 200) == []


def test_faculty_roster_matches_equivalent_cohort_labels(campus):
    admin = login(campus, "root-admin")
    for username, branch, semester, section in (
        ("cohort-student", "Computer Science\u00a0and Engineering", 5, "E"),
        ("other-section", "CSE", 5, "F"),
        ("other-semester", "CSE", 4, "E"),
        ("other-branch", "Computer Science and Engineering (AI)", 5, "E"),
    ):
        assert_status(campus.post("campus/accounts", headers=admin, json={
            "username": username, "full_name": username, "email": f"{username}@example.edu",
            "password": PASSWORD, "branch": branch, "semester": semester, "section": section,
        }), 201)
    provision(campus, admin, "campus-teacher", role="FACULTY")
    provision(campus, admin, "other-teacher", role="FACULTY")
    directory = assert_status(campus.get("campus/directory", headers=admin), 200)
    faculty_id = next(f["id"] for f in directory["faculty"] if f["campus_id"] == "campus-teacher")
    assert_status(campus.post("campus/classes", headers=admin, json={
        "faculty_id": faculty_id, "semester": 5, "academic_year": "2026-2027",
        "branch": "Computer Science & Engineering", "section": "Section E",
        "subject_code": "CS501", "subject_name": "Networks",
        "day": "Monday", "period": 1, "start": "09:00", "end": "10:00", "room": "201",
    }), 201)

    teacher = login(campus, "campus-teacher")
    other_teacher = login(campus, "other-teacher")
    student = login(campus, "cohort-student")
    scope = {"branch": "CSE", "semester": 5, "section": "e"}
    roster = assert_status(campus.get("faculty-portal/students", headers=teacher, params=scope), 200)
    assert [entry["enrollment_number"] for entry in roster] == ["cohort-student"]
    assert assert_status(campus.get("faculty-portal/students", headers=other_teacher, params=scope), 200) == []
    assert len(assert_status(campus.get("timetable", headers=student), 200)) == 1

    subject = assert_status(campus.get("faculty-portal/classes", headers=teacher), 200)[0]
    mark = {"student_id": roster[0]["id"], "subject_id": subject["subject_id"],
            "marks": 18, "maximum_marks": 20, "assessment_type": "SESSIONAL_1"}
    assert_status(campus.post("faculty-portal/marks", headers=teacher, json=mark), 200)
    assert_status(campus.post("faculty-portal/marks", headers=other_teacher, json=mark), 403)
    attendance = {"student_id": mark["student_id"], "subject_id": mark["subject_id"],
                  "status": "PRESENT", "date": date.today().isoformat(), "class_number": 1}
    assert_status(campus.post("faculty-portal/attendance", headers=teacher, json=[attendance]), 200)
    assert assert_status(campus.get("attendance/summary", headers=student), 200)["total_classes"] == 1


def test_application_decision_and_email(campus, monkeypatch):
    sent = []
    monkeypatch.setattr(email_delivery, "send_email", lambda *message: sent.append(message))
    admin = login(campus, "root-admin")
    teacher = provision(campus, admin, "teacher-account", role="FACULTY")
    assert teacher["id"]
    challenge = assert_status(campus.get("auth/captcha"), 200)
    application = {
        "full_name": "Demo Applicant", "date_of_birth": "2005-05-01", "gender": "Prefer not to say",
        "phone": "9876543201", "email": "pending@example.edu", "address": "Campus Street, Nitte",
        "guardian_name": "Demo Guardian", "guardian_phone": "9876543202", "guardian_email": "guardian@example.edu",
        "blood_group": "O+", "usn": "4NM26CS101", "branch": "Computer Science", "semester": "sem 5",
        "section": "Section E", "admission_year": date.today().year - 2, "admission_type": "REGULAR",
        "previous_qualification": "PUC", "password": PASSWORD,
        "captcha_id": challenge["captcha_id"], "captcha_solution": CAPTCHA_ANSWER,
    }
    assert_status(campus.post("auth/register", json=application), 202)
    new_challenge = assert_status(campus.get("auth/captcha"), 200)
    assert_status(campus.post("auth/login", json={"identifier": application["usn"], "password": PASSWORD,
        "captcha_id": new_challenge["captcha_id"], "captcha_solution": CAPTCHA_ANSWER}), 401)
    applications = assert_status(campus.get("auth/applications", headers=admin), 200)
    entry = applications["items"][0]
    assert "password_hash" not in entry
    assert_status(campus.patch(f"auth/applications/{entry['id']}", headers=admin,
                              json={"status": "APPROVED"}), 200)
    entry_owner = login(campus, application["usn"])
    profile = assert_status(campus.get("auth/me", headers=entry_owner), 200)
    assert profile["semester"] == 5 and profile["section"] == "E"
    email_delivery.deliver_pending()
    email_delivery.deliver_pending()
    assert len(sent) == 1 and sent[0][0] == "pending@example.edu"
    challenge = assert_status(campus.get("auth/captcha"), 200)
    application.update(email="rejected@example.edu", usn="4NM26CS102", phone="9876543209",
                       captcha_id=challenge["captcha_id"])
    assert_status(campus.post("auth/register", json=application), 202)
    rejected = assert_status(campus.get("auth/applications", headers=admin), 200)["items"][0]
    assert_status(campus.patch(f"auth/applications/{rejected['id']}", headers=admin,
                              json={"status": "REJECTED"}), 422)
    assert_status(campus.patch(f"auth/applications/{rejected['id']}", headers=admin,
                              json={"status": "REJECTED", "reason": "USN could not be verified."}), 200)
    email_delivery.deliver_pending()
    assert sent[-1][0] == "rejected@example.edu" and "USN could not be verified" in sent[-1][2]



def test_attendance_mail_assessment_lock_and_reports(campus, monkeypatch):
    admin = login(campus, "root-admin")
    provision(campus, admin, "student-one")
    provision(campus, admin, "student-two", section="B")
    provision(campus, admin, "assigned-faculty", role="FACULTY")
    directory = assert_status(campus.get("campus/directory", headers=admin), 200)
    student_id = next(entry["id"] for entry in directory["students"] if entry["campus_id"] == "student-one")
    schedule = {"faculty_id": directory["faculty"][0]["id"], "semester": 7, "academic_year": "2026-2027",
                "branch": "CSE", "section": "A", "subject_code": "CSE701", "subject_name": "Java",
                "day": "Monday", "period": 1, "start": "09:00", "end": "10:00", "room": "201"}
    assert_status(campus.post("campus/classes", json=schedule, headers=admin), 201)
    assert_status(campus.post("campus/classes", json={**schedule, "section": "B", "period": 2,
                  "room": "202", "start": "09:30", "end": "10:15"}, headers=admin), 409)
    assert_status(campus.post("campus/classes", json={**schedule, "period": 2, "start": "10:00",
                  "end": "11:00"}, headers=admin), 201)
    teacher, student, peer = [login(campus, name) for name in ("assigned-faculty", "student-one", "student-two")]
    subject_id = assert_status(campus.get("faculty-portal/classes", headers=teacher), 200)[0]["subject_id"]
    sent = []
    monkeypatch.setattr(email_delivery, "send_email", lambda *message: sent.append(message))
    attendance = {"student_id": student_id, "subject_id": subject_id,
                  "date": date.today().isoformat(), "status": "ABSENT", "class_number": 1}
    for _ in range(2):
        assert_status(campus.post("faculty-portal/attendance", json=[attendance], headers=teacher), 200)
    email_delivery.deliver_pending()
    email_delivery.deliver_pending()
    assert len(sent) == 1 and "Period: 1" in sent[0][2]
    assert_status(campus.post("faculty-portal/attendance", json=[{**attendance, "status": "PRESENT"}], headers=teacher), 200)
    email_delivery.deliver_pending()
    assert len(sent) == 2 and "corrected" in sent[1][2]
    mark = {"student_id": student_id, "subject_id": subject_id, "assessment_type": "MSE1",
            "marks": 22, "maximum_marks": 25, "lock": True}
    assert_status(campus.post("faculty-portal/marks", json=mark, headers=teacher), 200)
    assert_status(campus.post("faculty-portal/marks", json={**mark, "marks": 24}, headers=teacher), 409)
    results = assert_status(campus.get("marks?semester=7", headers=student), 200)
    assert [m["marks"] for m in results["marks_list"]] == [22]
    params = {"semester": 7, "student_id": student_id}
    for path in ("reports/marksheet", "reports/attendance/student"):
        for headers in (student, teacher, admin):
            response = assert_status(campus.get(path, params=params, headers=headers), 200)
            assert response.content.startswith(b"%PDF")
        assert_status(campus.get(path, params=params, headers=peer), 404)
    class_params = {"semester": 7, "subject_id": subject_id, "branch": "CSE", "section": "A",
                    "start": date.today().isoformat(), "end": date.today().isoformat()}
    assert assert_status(campus.get("reports/attendance/class", params=class_params,
                                    headers=teacher), 200).content.startswith(b"%PDF")
    assert_status(campus.get("reports/attendance/class", params=class_params, headers=student), 403)

    term = assert_status(campus.get("campus/directory", headers=admin), 200)["semesters"][0]["id"]
    fee = assert_status(campus.put("campus/fees", headers=admin, json={
        "student_id": student_id, "semester_id": term, "total_fee": "100.00",
        "fee_heads": {"Tuition": "80.00", "Lab": "20.00"},
    }), 200)
    payment = {"fee_id": fee["id"], "amount": "33.33", "reference": "test-upi-1", "mode": "UPI"}
    first = assert_status(campus.post("campus/payments", headers=admin, json=payment), 201)
    retry = assert_status(campus.post("campus/payments", headers=admin, json=payment), 201)
    assert first["id"] == retry["id"]
    assert_status(campus.post("campus/payments", headers=admin, json={**payment, "amount": "34.00"}), 409)
    second = assert_status(campus.post("campus/payments", headers=admin,
        json={**payment, "amount": "66.67", "reference": "test-upi-2"}), 201)
    assert first["receipt_number"] != second["receipt_number"]
    assert assert_status(campus.get("fees", headers=student), 200)[0]["remaining_due"] == 0
    receipt_path = f"fees/payments/{first['id']}/receipt"
    assert assert_status(campus.get(receipt_path, headers=student), 200).content.startswith(b"%PDF")
    assert assert_status(campus.get(receipt_path, headers=admin), 200).content.startswith(b"%PDF")
    assert_status(campus.get(receipt_path, headers=peer), 404)


def test_account_lock_and_admin_disable(campus):
    admin = login(campus, "root-admin")
    account = provision(campus, admin, "lockable-student")
    for _ in range(5):
        challenge = assert_status(campus.get("auth/captcha"), 200)
        assert_status(campus.post("auth/login", json={"identifier": "lockable-student", "password": "incorrect",
            "captcha_id": challenge["captcha_id"], "captcha_solution": CAPTCHA_ANSWER}), 401)
    challenge = assert_status(campus.get("auth/captcha"), 200)
    assert_status(campus.post("auth/login", json={"identifier": "lockable-student", "password": PASSWORD,
        "captcha_id": challenge["captcha_id"], "captcha_solution": CAPTCHA_ANSWER}), 423)
    provision(campus, admin, "disable-student")
    student = login(campus, "disable-student")
    profiles = assert_status(campus.get("campus/students?search=disable-student", headers=admin), 200)
    target = profiles["items"][0]["user_id"]
    assert_status(campus.patch(f"campus/accounts/{target}/status", headers=admin, json={"active": False}), 200)
    assert_status(campus.get("auth/me", headers=student), 401)


def test_expired_jwt(campus):
    from app.core.security import create_access_token
    from app.models.all_models import User

    with email_delivery.SessionLocal() as db:
        user = db.query(User).filter_by(username="root-admin").one()
        token = create_access_token(user.username, user.role.value, user.password_hash, timedelta(minutes=-1))
    assert_status(campus.get("auth/me", headers={"Authorization": f"Bearer {token}"}), 401)


def test_api_access_inventory():
    public = {(method, path) for path, ops in app.openapi()["paths"].items()
              for method, operation in ops.items() if not operation.get("security")}
    assert public == {
        ("get", "/api/v1/health"),
        *(("get", "/api/v1/auth/" + name) for name in ("options", "captcha", "registration-options")),
        *(("post", "/api/v1/auth/" + name) for name in (
            "login", "portal/{portal}/login","refresh","register", "forgot-password", "verify-code", "reset-password",
            "application/login", "application/recovery", "application/logout")),
    }


def test_schedule_catalog_reference(campus):
    admin = login(campus, "root-admin")
    provision(campus, admin, "roster-teacher", role="FACULTY")
    directory = lambda: assert_status(campus.get("campus/directory", headers=admin), 200)
    data = directory()
    form = dict(faculty_id=data["faculty"][0]["id"], branch="CSE", semester=5,
                academic_year="2026-2027", subject_code="CS501", subject_name="Networks",
                section="E", day="Tuesday", period=1, start="09:00", end="10:00", room="L1")
    assert_status(campus.post("campus/classes", headers=admin, json=form), 201)
    data = directory()
    slot = data["classes"][0]
    subject = data["subjects"][0]
    assert subject["id"] == slot["subject_id"] and subject["branch"] in data["branches"]
    url = f"campus/classes/{slot['id']}"
    form.update(subject_id=subject["id"], room="L2")
    assert_status(campus.put(url, headers=admin, json=form), 200)
    assert_status(campus.put(url, headers=admin, json=dict(form, subject_code="CS999")), 409)
    assert_status(campus.put(url, headers=admin, json=dict(form, start="09:00Z")), 422)
    assert len(directory()["subjects"]) == 1


def test_demo_contact_survives_catalog_refresh(campus):
    import json
    from seed_nmam_cse import CATALOG, import_catalog
    from seed_faculty_logins import faculty_rows
    from app.models.nmam_cse import NMAMCSEFacultyProfile
    from app.models.all_models import Faculty, EmailLog
    from app.core.security import verify_password
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    catalog["faculty"] = catalog["faculty"][:2]
    with email_delivery.SessionLocal() as db:
        import_catalog(db, catalog, 2024)
        rows = list(faculty_rows(db))
        db.commit()
        assert len({row[-1] for row in rows}) == 2
        import_catalog(db, catalog, 2024)
        db.commit()
        for p in db.query(NMAMCSEFacultyProfile):
            f = db.get(Faculty, p.faculty_id)
            assert p.details["email"] == p.email == f.email == f.user.email
            assert p.email.endswith("@nmamit.example")
            assert verify_password(next(row[-1] for row in rows if row[2] == p.email), f.user.password_hash)
        assert db.query(EmailLog).count() == 0


def test_session_requires_current_role(campus):
    from app.models.all_models import User
    from app.utils.enums import UserRole
    admin = login(campus, "root-admin")
    assert_status(campus.get("students/me", headers=admin), 403)
    with email_delivery.SessionLocal() as db:
        db.query(User).filter_by(username="root-admin").one().role = UserRole.FACULTY
        db.commit()
    assert_status(campus.get("auth/me", headers=admin), 401)
