from test_all_endpoints import (
    campus,
    login,
    assert_status,
    provision,
    PASSWORD,
    CAPTCHA_ANSWER,
)
from datetime import date, timedelta
from app.core import email_delivery
from app.models.all_models import Attendance, Student
from app.models.academic import LabHour
from app.api.routes.academic import natural
from types import SimpleNamespace


def test_labs_and_portal(campus):
    a = login(campus, "root-admin")
    challenge = campus.get("auth/captcha").json()
    assert_status(
        campus.post(
            "auth/login",
            json=dict(
                identifier="root-admin",
                password=PASSWORD,
                captcha_id=challenge["captcha_id"],
                captcha_solution=CAPTCHA_ANSWER,
            ),
        ),
        403,
    )
    for name in ["primary", "secondary", "unrelated"]:
        provision(campus, a, name, "FACULTY")
    provision(campus, a, "usn1")
    f = login(campus, "primary")
    other = login(campus, "unrelated")
    p = login(campus, "usn1")

    def post(url, body, h=a, status=200):
        return assert_status(campus.post(url, headers=h, json=body), status)

    directory = campus.get("campus/directory", headers=a).json()
    staff = {r["name"].lower(): r["id"] for r in directory["faculty"]}
    form = dict(
        faculty_id=staff["primary"],
        branch="CSE",
        semester=7,
        section="A",
        academic_year="2026-2027",
        day="Tuesday",
        period=1,
        subject_code="LAB7",
        subject_name="Laboratory",
        start="09:00",
        end="10:00",
        room="301",
    )
    post("campus/classes", form, status=201)
    sid = campus.get("exams/classes", headers=f).json()[0]["id"]
    with email_delivery.SessionLocal() as db:
        from app.models.all_models import Subject

        db.query(Subject).filter_by(subject_code="LAB7").update({"course_type": "LAB"})
        db.commit()
    post("academic/rooms", {"name": "L1", "capacity": 40})
    lab = dict(
        slot=sid,
        batch=1,
        lead=staff["primary"],
        assistant=staff["secondary"],
        room="L1",
        day="Tuesday",
        start="09:00",
        period=1,
    )
    url = "academic/labs"
    post(url, lab, status=409)
    post(url, dict(lab, day="Monday"), p, 403)
    lid = post(url, dict(lab, day="Auto"))["id"]
    post(url, dict(lab, day="Monday"), status=409)
    post("campus/classes", dict(form, day="Monday"), status=409)
    day = str(date.today() - timedelta(days=date.today().weekday()))
    path = url + "/" + str(lid)
    assert_status(campus.get(path + "?day=" + day, headers=other), 403)
    assert_status(campus.get("portals/admin/summary", headers=p), 403)
    person = campus.get(path + "?day=" + day, headers=f).json()[0]
    assert campus.get(url, headers=p).json()["blocks"][0]["end"] == "11:00"
    for state in ("PRESENT", "PRESENT", "ABSENT"):
        post(path, dict(day=day, marks={person["id"]: state}), f)
    def check_lab():
        summary = assert_status(campus.get("attendance/summary", headers=p), 200)
        lab = next(s for s in summary["subjects"] if s["subject_code"] == "LAB7")
        assert lab["total_classes"] == lab["lab_periods"] == lab["lab_absent"] == 2
        daily = assert_status(campus.get("attendance/day-wise", headers=p), 200)
        assert len(daily) == 2 and all(x["is_lab"] and x["lab_batch"] == 1 for x in daily)
    check_lab()
    with email_delivery.SessionLocal() as db:
        db.query(Subject).filter_by(subject_code="LAB7").update({"course_type": "IPCC_PBL"})
        db.commit()
        check_lab()
        assert db.query(Attendance).count() == db.query(LabHour).count() == 2
        assert all(
            a.status.value == "ABSENT" and a.edit_count == 1
            for a in db.query(Attendance)
        )
    assert (
        len(
            sorted(
                [SimpleNamespace(enrollment_number=str(i)) for i in range(80)],
                key=natural,
            )[40:80]
        )
        == 40
    )


def test_rotating_refresh(campus):
    challenge = campus.get("auth/captcha").json()
    hdr = {"X-Campus-Request": "browser"}
    assert_status(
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
    )
    old = campus.cookies["campus_refresh"]
    assert_status(campus.post("auth/refresh", headers=hdr), 200)
    assert old != campus.cookies["campus_refresh"]
    assert_status(campus.delete("services/sessions/current", headers=hdr), 200)
    assert_status(campus.post("auth/refresh", headers=hdr), 401)
