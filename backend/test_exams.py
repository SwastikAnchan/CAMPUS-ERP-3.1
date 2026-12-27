from datetime import date, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from io import BytesIO

import pytest
from openpyxl import Workbook
from sqlalchemy.exc import IntegrityError, OperationalError
from app.core.exams import calculate, Rules, gpa, maxima, upgrade
from app.core import email_delivery
from app.models.all_models import Mark, Faculty, EmailLog, Attendance
from app.models.exams import Score, Release
from app.models.nmam_cse import NMAMCSEFacultyProfile
from app.api.routes.exams import run_scheduled
from test_all_endpoints import campus, login, provision, assert_status


def evaluate(kind="THEORY", present=85, approved=False, policy=None, **scores):
    r = policy or Rules()
    entries = {}
    for key, maximum in maxima(kind, r.default, r).items():
        mark = scores.get(key, maximum)
        if mark is None:
            continue
        entries[key] = SimpleNamespace(
            score=mark if mark != "ABSENT" else None,
            maximum=Decimal(maximum),
            status="ABSENT" if mark == "ABSENT" else "ENTERED",
            scaled=Decimal(mark // 2) if key == "SEE" and mark != "ABSENT" else None,
        )
    return calculate(kind, r.default, r, entries, present, 100, approved)


@pytest.mark.parametrize(
    "total,letter",
    [
        (100, "O"),
        (90, "O"),
        (89, "A+"),
        (80, "A+"),
        (79, "A"),
        (70, "A"),
        (69, "B+"),
        (60, "B+"),
        (59, "B"),
        (55, "B"),
        (54, "C"),
        (50, "C"),
        (49, "P"),
        (40, "P"),
        (39, "F"),
        (0, "F"),
    ],
)
def test_grades(total, letter):
    assert evaluate("CIE_ONLY", INTERNAL1=total)["grade"] == letter


def test_calculation():
    assert evaluate(MSE3=0)["cie"] == 50
    assert evaluate(MSE1=None)["cie"] is None
    assert evaluate(MSE1="ABSENT")["cie"] == 30
    assert evaluate(MSE1=0)["cie"] == 30
    assert evaluate(MSE1=0, MSE2=0)["grade"] == "N"
    assert evaluate(SEE=38)["grade"] == "F"
    assert evaluate(SEE="ABSENT")["grade"] == "Ab"
    assert evaluate(present=74, approved=True)["grade"] == "N"
    assert evaluate(present=75)["grade"] == "N"
    assert evaluate(present=75, approved=True)["grade"] == "N"
    assert evaluate(present=76,approved=True)["grade"]=="O"
    assert evaluate(present=84)["grade"] is None
    assert evaluate(present=85)["grade"]=="O"
    assert evaluate("LAB", LAB_MSE=0)["cie"] == 20
    assert evaluate("IPCC_PBL", LAB_MSE=0,RECORD=0,CONDUCTION=0)["grade"] == "N"
    assert evaluate("IPCC_PBL", MSE1=0, MSE2=9)["grade"] == "N"
    assert evaluate("IPCC_PBL", LAB_MSE=0, MSE1=0, MSE2=10)["cie"] == 20
    assert evaluate("CIE_ONLY", INTERNAL1=Decimal("89.9"))["grade"] == "A+"
    assert (
        evaluate("CIE_ONLY", INTERNAL1=Decimal("89.9"), policy=Rules(rounding="up"))[
            "grade"
        ]
        == "O"
    )
    assert evaluate(policy=Rules(total_min=80), SEE=40)["grade"] == "F"
    r = Rules()
    r.default.mse3 = True
    assert evaluate(policy=r, MSE3=0)["cie"] == 36.666667
    semester = [dict(credits=3, points=10), dict(credits=1, points=0)]
    assert gpa(semester) == 7.5
    assert gpa(semester + [dict(credits=2, points=6)]) == 7


@pytest.mark.parametrize("integrated", [False, True])
def test_exam_flow(campus, integrated):
    a = login(campus, "root-admin")
    provision(campus, a, "learner")
    provision(campus, a, "second", section="B")
    provision(campus, a, "lecturer", role="FACULTY")
    f = login(campus, "lecturer")
    p = login(campus, "learner")
    peer = login(campus, "second")
    directory = campus.get("campus/directory", headers=a).json()
    fid = directory["faculty"][0]["id"]
    schedule = dict(
        faculty_id=fid,
        semester=7,
        academic_year="2026-2027",
        branch="CSE",
        section="A",
        subject_code="CS700",
        subject_name="Networks",
        day="Monday",
        period=1,
        start="09:00",
        end="10:00",
        room="1",
    )
    assert_status(campus.post("campus/classes", headers=a, json=schedule), 201)

    from app.models.services import Office
    from app.models.all_models import User
    for name,role in [('chief','HOD'),('officer','EXAM_CELL')]:
        provision(campus,a,name,"FACULTY")
        with email_delivery.SessionLocal() as db:
            db.add(Office(user_id=db.query(User).filter_by(username=name).one().id,name=role,department="Computer Science & Engineering"))
            db.commit()
    head=login(campus,"chief",portal="hod")
    cell=login(campus,"officer",portal="examination")
    def get(path, h=a, status=200):
        return assert_status(campus.get("exams/" + path, headers=h), status)

    def post(path, data, h=a, status=200):
        return assert_status(campus.post("exams/" + path, headers=h, json=data), status)

    page = assert_status(
        campus.get(
            "campus/directory?list_page=1&collection=people&list_search=learner",
            headers=a,
        ),
        200,
    )
    assert page["total"] == 1
    assert_status(
        campus.get(
            "campus/directory?list_page=1&collection=people&format=csv", headers=p
        ),
        403,
    )
    slot = get("classes", f)[0]
    sid = slot["subject_id"]
    if integrated:
        from app.models.all_models import Subject
        with email_delivery.SessionLocal() as db:
            db.get(Subject, sid).course_type = "IPCC_PBL"
            db.commit()
    sheet = "sheet/" + str(slot["id"])
    workflow = "review/" + str(slot["id"])
    st = get(sheet, f)["rows"][0]["student_id"]
    for h in [a, p, f]:
        get("overview", h)
    settings = get("settings")
    assert_status(campus.put("exams/settings", json=settings["rules"], headers=a), 200)

    def enter(code, score, h=f, status=200, action="save"):
        post(
            sheet,
            dict(code=code, rows=[dict(usn="learner", score=score)], action=action),
            h,
            status,
        )

    if integrated:
        for code, mark in [("LAB_MSE",30), ("CONDUCTION",10), ("RECORD",10)]:
            enter(code, mark)
    enter("MSE1", 21, status=422)
    enter("MSE1", -1, status=422)
    enter("MSE1", 20)
    assert get("mine", p)[0]["scores"] == {}
    enter("MSE1", 20, action="lock")
    locked = get("mine", p)[0]
    assert locked["cie_review"] == "FacultyLocked"
    assert set(locked["scores"]) == {"MSE1"}
    assert locked["scores"]["MSE1"]["score"] == 20
    assert not locked["scores"]["MSE1"]["published"]
    assert locked["cie"] is None
    assert get("mine", peer) == []
    enter("MSE1", 11, status=409)
    enter("MSE1", 0, f, action="unlock")
    assert get("mine", p)[0]["scores"] == {}
    from pypdf import PdfReader

    def marksheet():
        response = assert_status(
            campus.get("reports/marksheet?semester=7", headers=p), 200
        )
        return "".join(
            page.extract_text() for page in PdfReader(BytesIO(response.content)).pages
        )

    enter("MSE1", 20, action="lock")
    assert "MSE1" not in marksheet()
    enter("MSE1", 0, f, action="unlock")
    enter("MSE1",20,action="publish",status=403)
    enter("SEE",81,status=403)
    enter("SEE",81,a,status=403)
    enter("SEE",81,cell,status=409)
    for code,maximum in zip(("TASK1","TASK2","TASK3"),(4,4,2)):
        enter(code,maximum)
    url = f"exams/upload/{slot['id']}/MSE2"
    assert_status(
        campus.post(url, headers=f, files={"file": ("m.csv", "usn,score\nlearner,21")}),
        422,
    )
    book = Workbook()
    book.active.append(["usn", "score"])
    book.active.append(["learner", 20])
    stream = BytesIO()
    book.save(stream)
    assert_status(
        campus.post(url, headers=f, files={"file": ("m.xlsx", stream.getvalue())}), 200
    )
    with email_delivery.SessionLocal() as db:
        for i in range(5):
            db.add(
                Attendance(
                    student_id=st,
                    subject_id=sid,
                    date=date.today(),
                    class_number=i + 1,
                    status="PRESENT" if i else "ABSENT",
                )
            )
        db.commit()
        db.add(
            Score(
                student_id=st,
                subject_id=sid,
                code="MSE3",
                maximum=20,
                score=21,
                status="ENTERED",
            )
        )
        with pytest.raises(
            (IntegrityError, OperationalError), match="valid_exam_score"
        ):
            db.commit()
        db.rollback()
        db.add(
            Mark(
                student_id=st,
                subject_id=sid,
                assessment_type="MSE3",
                maximum_marks=25,
                marks=22,
                is_locked=True,
            )
        )
        db.commit()
        upgrade(db)
        upgrade(db)
        assert db.query(Score).filter_by(code="MSE3").one().locked
    def sign(h,action):
        assert_status(campus.post(f"academic/review/{slot['id']}",headers=h,json={"action":action}),200)
    sign(f,"submit")
    provisional = get("mine", p)[0]
    assert provisional["cie_review"] == "Submitted"
    assert get("mine", peer) == []
    if integrated:
        assert provisional["scores"]["LAB_MSE"]["score"] == 30
        assert provisional["breakdown"]["PBL"] == 20
        assert provisional["theory"] == 30 and provisional["cie"] == 50
    assert provisional["scores"]["TASK3"]["score"] == 2
    assert provisional["scores"]["MSE1"]["score"] == 20
    assert "MSE1" not in marksheet()
    assert_status(campus.post(f"academic/review/{slot['id']}",headers=head,
                              json={"action":"return","note":"Check tasks"}),200)
    assert not get("mine", p)[0]["scores"]
    sign(f,"submit")
    sign(head,"approve")
    assert get("mine", p)[0]["cie_review"] == "Approved"
    sign(cell,"lock")
    assert get("mine",p)[0]["scores"]["MSE1"]["score"]==20
    assert "MSE1" in marksheet()
    enter("SEE",81,cell)
    assert "SEE" not in get("mine",p)[0]["scores"]
    assert get(sheet,cell)["rows"][0]["see"]==40.5
    post(workflow, {"action":"verify"},a,403)
    post(workflow, {"action":"verify"},cell,409)
    post(f"request/{sid}", dict(reason="Medical"), p)
    post(f"approve/{slot['id']}/{st}", dict(reason="Medical"),head)
    post(workflow, dict(action="verify"),cell)
    post(workflow, dict(action="publish"), f, 403)
    assert get("results", p)["cards"] == []
    post(workflow, dict(action="publish"),cell)
    assert_status(campus.put(f"campus/classes/{slot['id']}", headers=a,
                             json=dict(schedule, section="C")), 409)
    card = get("results", p)["cards"][0]
    assert card["sgpa"] == 10
    enter("SEE", 20, cell, status=409)
    get("card/" + card["ref"], peer, 404)
    assert get("card/" + card["ref"], p).content.startswith(b"%PDF")
    for fmt in ["csv", "pdf"]:
        get(f"report/{slot['id']}/{fmt}",cell)
    post(workflow, dict(action="unpublish"),cell)
    get("card/" + card["ref"], p, 404)
    enter("SEE", 60, cell)
    post(workflow, dict(action="verify"),cell)
    post(workflow, dict(action="schedule", at="2099-01-01T12:00:00Z"),cell)
    with email_delivery.SessionLocal() as db:
        db.query(Release).filter_by(state="Verified").update(
            {"scheduled": datetime.utcnow() - timedelta(seconds=2)}
        )
        db.commit()
    run_scheduled(email_delivery.SessionLocal)
    assert get("results", p)["cards"][0]["version"] == 2
    assert get("notifications", p)["unread"] == 2
    post("read", {}, p)
    assert get("notifications", p)["unread"] == 0
    with email_delivery.SessionLocal() as db:
        fac = db.get(Faculty, fid)
        fac.user.is_active = False
        db.add(
            NMAMCSEFacultyProfile(
                site_id="T",
                faculty_id=fid,
                name=fac.full_name,
                email=fac.email,
                designation="Professor",
                directory_only=True,
                details={},
            )
        )
        db.commit()
    assert len(get("settings")["faculty"]) == 1
    post("activate", [fid])
    with email_delivery.SessionLocal() as db:
        assert db.get(Faculty, fid).user.is_active
        assert (
            db.query(EmailLog).filter(EmailLog.dedupe_key.like("welcome:%")).count()
            == 1
        )
    assert_status(
        campus.post(
            "exams/import",
            headers=a,
            files={
                "file": (
                    "s.csv",
                    "usn,full_name,email,branch,semester,section\nABC,Test User,abc@example.edu,CSE,7,A",
                )
            },
        ),
        200,
    )
    post(f"promote/{slot['id']}", {})
    assert get(sheet)["rows"] == []
