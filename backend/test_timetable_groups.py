from datetime import datetime, timedelta

from app.core import email_delivery
from app.models.academic import Lab, LectureGroup, LectureGroupMember, Member
from app.models.all_models import Faculty, Semester, Student, Subject, TimetableSlot, User
from app.models.services import SessionRecord
from test_all_endpoints import assert_status, campus, login, provision


def test_electives_are_private_and_lab_references_are_preserved(campus):
    admin = login(campus, "root-admin")
    provision(campus, admin, "lab-faculty", role="FACULTY")
    provision(campus, admin, "other-faculty", role="FACULTY")
    provision(campus, admin, "elective-student")
    provision(campus, admin, "elective-peer")
    with email_delivery.SessionLocal() as db:
        students = db.query(Student).order_by(Student.id).all()
        for student in students:
            student.current_semester = 6
        employee = db.query(Faculty).join(User).filter(User.username == "lab-faculty").one()
        other = db.query(Faculty).join(User).filter(User.username == "other-faculty").one()
        term = Semester(semester_number=6, academic_year="2026-2027")
        db.add(term)
        db.flush()
        for i, code in enumerate(("CS2201-1", "CS2211-1@2026", "CS3321-1", "CS2331-1", "CS3602-1")):
            course = Subject(semester_id=term.id, branch=students[0].branch,
                             subject_code=code, subject_name=code, credits=3)
            db.add(course)
            db.flush()
            if i < 4:
                for day in ("Monday", "Tuesday", "Wednesday"):
                    slot = TimetableSlot(
                        semester=6, branch=course.branch, section="A", day_of_week=day,
                        period_number=1 + i // 2, subject_id=course.id, subject_name=code,
                        subject_code=code, faculty_id=employee.id, start_time="09:00",
                        end_time="09:55", room_number=f"NF-{15 + i}",
                    )
                    db.add(slot)
                    db.flush()
                    db.add(LectureGroup(slot_id=slot.id, batch=1 + i % 2))
            else:
                anchor = TimetableSlot(
                    semester=6, branch=course.branch, section="A", day_of_week="Lab",
                    period_number=0, subject_id=course.id, subject_name=code,
                    subject_code=code, faculty_id=employee.id, start_time="00:00",
                    end_time="00:00", room_number="LAB-REFERENCE",
                )
                db.add(anchor)
                db.flush()
                lab = Lab(slot=anchor.id, batch=1, lead=employee.id, assistant=other.id, day="Friday",
                          start="13:55", end="15:55", period=5, room="CSL-33")
                db.add(lab)
                db.flush()
                db.add(Member(lab=lab.id, student=students[0].id))
        db.commit()
        assert db.query(LectureGroupMember).count() == 0

    student = login(campus, "elective-student")
    peer = login(campus, "elective-peer")
    path = "timetable/professional-electives"
    assert assert_status(campus.get(path, headers=student), 200)["available"]
    assert_status(campus.get(path, headers=admin), 403)
    assert assert_status(campus.get("timetable", headers=student), 200) == []
    assert len(assert_status(campus.get("academic/labs", headers=student), 200)["blocks"]) == 1
    data = {"group_1": "CS2211-1", "group_2": "CS2331-1"}
    assert_status(campus.post(path, headers=student, json=data), 200)
    assert_status(campus.post(path, headers=student, json=data), 200)
    assert_status(campus.post(path, headers=student, json={**data, "group_2": "CS3321-1"}), 409)
    slots = assert_status(campus.get("timetable", headers=student), 200)
    assert len(slots) == 6 and {slot["subject_code"] for slot in slots} == {"CS2211-1@2026", "CS2331-1"}
    assert assert_status(campus.get("timetable", headers=peer), 200) == []
    faculty = login(campus, "lab-faculty")
    with email_delivery.SessionLocal() as db:
        course = db.query(Subject).filter_by(subject_code="CS2331-1").one()
        subject_id = course.id
    roster = assert_status(campus.get("faculty-portal/students", headers=faculty, params={"subject_id": subject_id}), 200)
    assert [student["enrollment_number"] for student in roster] == ["elective-student"]


def test_tracked_expiry_overrides_unexpired_bearer(campus):
    admin = login(campus, "root-admin")
    with email_delivery.SessionLocal() as db:
        record = db.query(SessionRecord).one()
        record.expires = datetime.utcnow() - timedelta(seconds=1)
        db.commit()
    assert_status(campus.get("auth/me", headers=admin), 401)
