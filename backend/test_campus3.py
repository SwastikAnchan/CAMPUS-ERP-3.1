from test_all_endpoints import (
    campus,
    login,
    provision,
    assert_status,
    CAPTCHA_ANSWER,
    PASSWORD,
)
from app.core import email_delivery
from app.models.services import Office
from app.models.all_models import User
from datetime import date


def test_offices_services_work_and_permissions(campus, monkeypatch):
    from app.api.routes import services
    from datetime import timedelta
    due = services.campus_today()
    a = login(campus, "root-admin")
    with email_delivery.SessionLocal() as db:
        uid = db.query(User).filter_by(username="root-admin").one().id
        db.add(Office(user_id=uid, name="SUPER_ADMIN"))
        db.commit()
    for name in ("head", "teacher", "cell"):
        provision(campus, a, name, "FACULTY")
    provision(campus, a, "learner")
    provision(campus, a, "outside", section="B")
    p = login(campus, "learner")
    other = login(campus, "outside")
    f = login(campus, "teacher")

    def get(path, h=a, status=200):
        return assert_status(campus.get(path, headers=h), status)

    def send(path, data, h=a, method="post", status=200):
        return assert_status(campus.request(method, path, headers=h, json=data), status)

    send("services/office", dict(name="EXAM_CELL", username="teacher"), f, "put", 403)
    su=login(campus,"root-admin",portal="superadmin")
    for name, role in [("head", "HOD"), ("cell", "EXAM_CELL")]:
        send("services/office", dict(name=role, username=name), su, "put")
    hod = login(campus,"head",portal="hod")
    cell = login(campus,"cell",portal="examination")
    get("services/insights", hod)
    get("services/insights", a)
    get("services/insights", p, 403)
    get("campus/directory", cell, 403)
    people = get("services/directory?collection=people&list_page=1&list_search=teacher")
    assert people["total"] == 1
    teacher = next(
        t["id"]
        for t in get("campus/directory")["faculty"]
        if t["name"].lower() == "teacher"
    )
    form = dict(
        faculty_id=teacher,
        branch="CSE",
        semester=7,
        section="A",
        academic_year="2026-2027",
        day="Monday",
        period=16,
        subject_code="CS701",
        subject_name="Networks",
        start="09:00",
        end="10:00",
        room="R1",
    )
    send("campus/classes", form, status=201)
    slot = get("services/directory?collection=classes")["items"][0]["id"]
    assert get("exams/classes", cell)
    get(f"exams/review/{slot}", cell)
    get(f"exams/review/{slot}", f, 403)
    assert list(get(f"exams/sheet/{slot}", cell)["limits"]) == ["SEE"]
    send(f"exams/sheet/{slot}", dict(code="MSE1", rows=[{}]), cell, status=403)
    assert get("dashboard", p)["fee_status"] == "UNASSIGNED"
    send(
        "services/activities",
        dict(
            title="Study",
            kind="Assignment",
            detail="Coursework",
            day=due.isoformat(),
            slot_id=slot,
            maximum=10,
        ),
        f,
    )
    task = get("services/desk", p)["activities"][0]
    url = f"services/activities/{task['id']}/submit"
    from io import BytesIO
    from pypdf import PdfWriter
    output = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=300)
    writer.write(output)
    content = output.getvalue()
    def upload(headers, status, payload=content, mime="application/pdf"):
        assert_status(campus.post(url, headers=headers, files={"file": ("work.pdf", payload, mime)}), status)
    upload(other, 403)
    upload(p, 415, mime="image/png")
    upload(p, 422, b"%PDF-fake%%EOF")
    upload(p, 413, b"X" * (20*1024*1024+1))
    with monkeypatch.context() as patch:
        patch.setattr(services, "campus_today", lambda: due + timedelta(days=1))
        upload(p, 409)
    upload(p, 200, content[:-6] + b" " * (20 * 1024 * 1024 - len(content)) + content[-6:])
    upload(p, 200)
    sid = get("services/desk", f)["activities"][0]["work"][0]["id"]
    send(f"services/submissions/{sid}", dict(grade=11, feedback="Good"), f, "put", 422)
    send(f"services/submissions/{sid}", dict(grade=9, feedback="Good"), f, "put")
    upload(p, 409)
    path = f"services/submissions/{sid}/pdf"
    for actor in [p, f]:
        assert campus.get(path, headers=actor).content == content
    for actor in [other, a, hod, cell, login(campus, "head")]:
        get(path, actor, 403)
    send("faculty-portal/attendance",[dict(student_id=get("campus/directory")["students"][0]["id"],subject_id=get("exams/classes",f)[0]["subject_id"],date=date.today().isoformat(),class_number=1,status="PRESENT")],f)
    for kind, reviewer in [("Exam registration", cell), ("Bonafide certificate", hod)]:
        send("services/requests", dict(kind=kind, detail="Semester seven"), p)
        rid = get("services/desk", p)["requests"][0]["id"]
        path = f"services/requests/{rid}"
        result = dict(state="Approved", response="Verified")
        send(path, result, other, "patch", 403)
        send(path, result, hod if reviewer == cell else cell, "patch", 403)
        send(path, result, reviewer, "patch")
        get(path + "/pdf", other, 403)
        assert get(path + "/pdf", p).content.startswith(b"%PDF")
        get(f"services/documents?ids={rid}", p, 403)
        assert get(f"services/documents?ids={rid}", reviewer).content.startswith(b"PK")
        get(f"services/documents?ids={rid}", hod if reviewer == cell else cell, 403)
    send("campus/classes", dict(form, academic_year="2027-2028"), status=201)
    terms = get("campus/directory")["semesters"]
    person = next(
        t["id"] for t in get("campus/directory")["students"] if t["name"] == "Learner"
    )
    send(
        "campus/registrations",
        dict(student_id=person, semester_id=terms[-1]["id"]),
        status=201,
    )
    assert len(get("timetable", p)) == 1
    assert get("attendance/semesters", p)[0]["academic_year"] == "2026-2027"
    get(f"exams/sheet/{slot}", f)
    get("services/desk", hod)


def test_browser_cookie_and_revoke(campus):
    challenge = campus.get("auth/captcha").json()
    hdr = {"X-Campus-Request": "browser"}
    token = assert_status(
        campus.post(
            "auth/portal/admin/login",
            headers=hdr,
            json=dict(
                identifier="root-admin",
                password=PASSWORD,
                captcha_id=challenge["captcha_id"],
                captcha_solution=CAPTCHA_ANSWER,
            ),
        ),
        200,
    )["access_token"]
    assert token.startswith("cookie-")
    assert campus.get("auth/me").status_code == 200
    assert campus.delete("services/sessions/current").status_code == 403
    assert campus.delete("services/sessions/current", headers=hdr).status_code == 200
    assert campus.get("auth/me").status_code == 401


def test_batch_and_import(campus):
    from app.models.all_models import Fee, Student

    admin = login(campus, "root-admin")
    provision(campus, admin, "mentor", "FACULTY")
    for name in ("sun", "moon"):
        provision(campus, admin, name)
    p = login(campus, "sun")
    staff = login(campus, "mentor")
    card = campus.get("services/id-card", headers=p)
    assert card.content.startswith(b"%PDF")
    d = campus.get("campus/directory", headers=admin).json()
    teacher = d["faculty"][0]
    with email_delivery.SessionLocal() as db:
        year = db.query(Student).first().admission_year
    payload = dict(
        admission_year=year,
        section="A",
        branch="CSE",
        semester=7,
        year=year + 3,
        fee=1234,
    )
    ids = assert_status(
        campus.post("services/batch", headers=admin, json=payload), 200
    )["ids"]
    assert len(ids) == 2
    for _ in range(2):
        assert_status(
            campus.post(
                "services/batch", headers=admin, json=dict(payload, confirm=ids)
            ),
            200,
        )
    with email_delivery.SessionLocal() as db:
        assert db.query(Fee).count() == 2
    form = dict(
        faculty_id=teacher["id"],
        branch="CSE",
        semester=7,
        section="A",
        academic_year=f"{year + 3}-{year + 4}",
        day="Monday",
        period=1,
        subject_code="C701",
        subject_name="Networks",
        start="09:00",
        end="10:00",
        room="N1",
    )
    assert_status(campus.post("campus/classes", headers=admin, json=form), 201)
    day = date.today().strftime("%A")
    header = "employee_id,subject_code,section,day,period,start,end,room\n"
    row = f"{teacher['campus_id']},C701,A,{day},16,15:00,16:00,N2\n"
    for confirm, lines, status in [(False, 1, 200), (True, 2, 409), (True, 1, 200)]:
        assert_status(
            campus.post(
                "services/schedule",
                headers=admin,
                json=dict(content=header + row * lines, confirm=confirm),
            ),
            status,
        )
    assert len(campus.get("timetable", headers=p).json()) == 2
    slot = campus.get("timetable", headers=p).json()
    subject = campus.get("faculty-portal/classes", headers=staff).json()[0][
        "subject_id"
    ]
    for i, sid in enumerate(ids):
        entry = dict(
            student_id=sid,
            subject_id=subject,
            date=date.today().isoformat(),
            class_number=16,
            status="PRESENT",
        )
        assert_status(
            campus.post("faculty-portal/attendance", headers=staff, json=[entry]), 200
        )
        dashboard = campus.get("faculty-portal/dashboard", headers=staff).json()
        assert next(c for c in dashboard["today_classes"] if c["period"] == 16)[
            "pending"
        ] == (i == 0)
    assert campus.get("attendance/day-wise", headers=p).json()[0]["class_number"] == 16
