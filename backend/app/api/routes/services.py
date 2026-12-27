"""Campus services. Authorisation is checked again on each state transition."""

from datetime import date, datetime, timedelta, timezone
from io import BytesIO
from pypdf import PdfReader
from fastapi import UploadFile
from fastapi.responses import Response
from app.models.services import AssignmentPDF
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import func, or_, select
from app.core.dependencies import get_current_user, get_current_student, oauth2_scheme
from app.core.security import decode_access_token
from app.core.campus import office, student_slots
from app.core.cohorts import normalize_branch
from app.core.audit import audit
from app.core.pdf_reports import pdf_report
from app.db.database import get_db, serialize_writes
from app.models.all_models import (
    User,
    Student,
    Faculty,
    TimetableSlot,
    Subject,
    Semester,
    EmailLog,
    AuditLog,
)
from app.models.services import Office, Activity, Request, Submission, SessionRecord
from app.models.exams import Notification
from app.api.routes.exams import roster, transcript
from app.api.routes.faculty_portal import assigned_slots
from app.utils.enums import UserRole

router = APIRouter()
actor, database = Depends(get_current_user), Depends(get_db)
admins = ("ADMIN", "SUPER_ADMIN")
exam = ("Exam registration", "Revaluation")
student_kinds = (
    "Student leave",
    "Bonafide certificate",
    "Scholarship",
    "Internship",
    "Course feedback",
    "Mentoring appointment",
    *exam,
)
staff_kinds = ("Faculty leave", "Substitution")
teaching = ("Assignment", "Lesson plan", "Course coverage")
events = ("Academic calendar", "Examination", "Deadline")


def require(ok, message="Permission denied", status=403):
    if not ok:
        raise HTTPException(status, message)


def finish(db, u, action, obj, message):
    db.flush()
    audit(db, u.id, action, obj.__tablename__, getattr(obj, "id", None) or u.id)
    db.commit()
    return dict(message=message)


def dept(db, u):
    if u.student_profile:
        return u.student_profile.branch
    if u.faculty_profile:
        name = u.faculty_profile.department
        try:
            return normalize_branch(name)
        except ValueError:
            return name or "Administration"
    return "Administration"


class Input(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class Grant(Input):
    username: str = Field(min_length=1, max_length=255)
    name: Literal["SUPER_ADMIN", "HOD", "EXAM_CELL", "DEFAULT"]


@router.put("/office")
def grant(body: Grant, u=actor, db=database):
    serialize_writes(db, "accounts")
    require(office(db, u) == "SUPER_ADMIN")
    target = (
        db.query(User).filter(User.username == body.username, User.is_active).first()
    )
    require(
        target and target.id != u.id and target.role != UserRole.STUDENT,
        "Choose another active staff account",
        422,
    )
    if body.name == "DEFAULT":
        db.query(Office).filter_by(user_id=target.id).delete()
    else:
        require(
            (target.role == UserRole.ADMIN) == (body.name == "SUPER_ADMIN"),
            "Use an administrator for Super Admin or faculty for HOD and Exam Cell",
            422,
        )
        db.merge(Office(user_id=target.id, name=body.name, department=dept(db, target)))
    db.query(SessionRecord).filter_by(user_id=target.id).update({"revoked": True})
    audit(db, u.id, "OFFICE_CHANGE", "user", target.id, office=body.name)
    db.commit()
    return dict(message="Permissions updated. The account must sign in again.")


def reviewers(db, u):
    role = office(db, u)
    if role == "ADMIN":
        return Request.kind.in_(["Scholarship", "Internship", "Bonafide certificate"])
    if role == "EXAM_CELL":
        return Request.kind.in_(exam)
    if role == "HOD":
        return (
            Request.department == db.get(Office, u.id).department
        ) & Request.kind.notin_(exam)
    return Request.id < 0


class Application(Input):
    kind: str
    detail: str = Field(min_length=3, max_length=1800)
    start: date | None = None
    end: date | None = None


@router.post("/requests")
def apply(body: Application, u=actor, db=database):
    require(body.kind in (student_kinds if u.role == UserRole.STUDENT else staff_kinds))
    if "leave" in body.kind or body.kind == "Substitution":
        require(
            body.start and body.end and body.start <= body.end,
            "Choose a valid date range",
            422,
        )
    serialize_writes(db, "accounts")
    require(
        not db.query(Request)
        .filter_by(
            owner=u.id,
            kind=body.kind,
            state="Pending",
            detail=body.detail,
            start=body.start,
            end=body.end,
        )
        .first(),
        "Already submitted",
        409,
    )
    item = Request(owner=u.id, department=dept(db, u), **body.model_dump())
    db.add(item)
    return finish(db, u, "SERVICE_REQUEST", item, "Request submitted")


class Decision(Input):
    state: Literal["Approved", "Rejected"]
    response: str = Field(min_length=3, max_length=800)


@router.patch("/requests/{rid}")
def decide(rid: int, body: Decision, u=actor, db=database):
    serialize_writes(db, "accounts")
    item = (
        db.query(Request)
        .filter(Request.id == rid, Request.owner != u.id, reviewers(db, u))
        .with_for_update()
        .first()
    )
    require(item)
    require(item.state == "Pending", "Already reviewed", 409)
    if item.kind == "Exam registration" and body.state == "Approved":
        from app.api.routes.academic import eligible

        eligible(db, db.query(Student).filter_by(user_id=item.owner).one())
    item.state, item.response, item.reviewer = body.state, body.response, u.id
    db.add(
        Notification(
            user_id=item.owner,
            content=f"{item.kind} · {item.state}. Open Student services for details.",
        )
    )
    return finish(db, u, "SERVICE_" + item.state.upper(), item, "Decision saved")


@router.get("/requests/{rid}/pdf")
def document(rid: int, u=actor, db=database):
    item = db.get(Request, rid)
    require(item and item.owner == u.id and item.state == "Approved")
    if item.kind == "Exam registration":
        from app.api.routes.academic import eligible

        eligible(db, u.student_profile)
    return approved_pdf(item, u.student_profile)


@router.get("/documents")
def documents(
    ids: list[int] = Query(min_length=1, max_length=50), u=actor, db=database
):
    from fastapi import Response
    from io import BytesIO
    from zipfile import ZipFile, ZIP_DEFLATED

    require(office(db, u) in (*admins, "EXAM_CELL", "HOD"))
    rows = (
        db.query(Request, Student)
        .join(Student, Student.user_id == Request.owner)
        .filter(
            Request.id.in_(ids),
            Request.kind.in_(["Exam registration", "Bonafide certificate"]),
            Request.state == "Approved",
            reviewers(db, u),
        )
        .all()
    )
    require(len(rows) == len(set(ids)))
    out = BytesIO()
    with ZipFile(out, "w", ZIP_DEFLATED) as z:
        for item, person in rows:
            if item.kind == "Exam registration":
                from app.api.routes.academic import eligible

                eligible(db, person)
            z.writestr(f"NMAM-{item.id}.pdf", approved_pdf(item, person).body)
    audit(
        db, u.id, "DOCUMENT_EXPORT", "service_requests", rows[0][0].id, count=len(rows)
    )
    db.commit()
    return Response(
        out.getvalue(),
        media_type="application/zip",
        headers={
            "Cache-Control": "private, no-store",
            "Content-Disposition": "attachment; filename=documents.zip",
        },
    )


def approved_pdf(item, p):
    rid = item.id
    require(p and item.kind in ("Exam registration", "Bonafide certificate"))
    title = "Examination hall ticket" if item.kind in exam else item.kind
    return pdf_report(
        "campus-document.pdf",
        title,
        [
            f"Reference NMAM-{rid}  |  {p.full_name}  |  {p.enrollment_number}",
            item.department,
            "The institution confirms the student's registration."
            if item.kind not in exam
            else "Present this document with your student ID.",
        ],
        ["Approved scope", "Official remarks"],
        [[item.detail[:260], item.response[:260]]],
        "Authorised signature ____________________",
    )


@router.get("/transcript")
def consolidated(student=Depends(get_current_student), db=database):
    data = transcript(db, student.id)
    rows = [
        [c["semester"], r["code"], r["subject"], r["credits"], r["grade"]]
        for c in data["cards"]
        for r in c["rows"]
    ]
    require(rows, "No published results yet", 404)
    return pdf_report(
        "transcript.pdf",
        "Consolidated academic record",
        [student.full_name, student.enrollment_number, f"CGPA {data['cgpa']}"],
        ["Semester", "Code", "Course", "Credits", "Grade"],
        rows,
    )


class Post(Input):
    kind: str
    title: str = Field(min_length=2, max_length=160)
    detail: str = Field(min_length=2, max_length=2400)
    day: date
    slot_id: int | None = None
    maximum: int | None = Field(default=None, ge=1, le=1000)


@router.post("/activities")
def create(body: Post, u=actor, db=database):
    role = office(db, u)
    if body.kind in teaching:
        require(
            role in ("FACULTY", "ADMIN")
            and body.slot_id
            and assigned_slots(db, u).filter_by(id=body.slot_id).first()
        )
        if body.kind == "Assignment":
            require(
                body.maximum and body.day >= campus_today(),
                "Choose a current or future deadline and valid maximum",
                422,
            )
    else:
        require(
            body.kind in events and role in (*admins, "EXAM_CELL") and not body.slot_id
        )
    item = Activity(author=u.id, **body.model_dump())
    db.add(item)
    return finish(db, u, "PUBLISH_ACTIVITY", item, "Published")


def visible(db, u):
    q = db.query(Activity)
    if office(db, u) in ("HOD", "EXAM_CELL"):
        return q.filter(Activity.slot_id == None)
    if u.role == UserRole.STUDENT:
        ids = student_slots(db, u.student_profile).with_entities(TimetableSlot.id)
    elif u.role == UserRole.ADMIN:
        return q
    else:
        ids = assigned_slots(db, u).with_entities(TimetableSlot.id)
    return q.filter(or_(Activity.slot_id == None, Activity.slot_id.in_(ids.statement)))


MAX_PDF = 20 * 1024 * 1024
IST = timezone(timedelta(hours=5, minutes=30))


def campus_today():
    return datetime.now(IST).date()


def read_pdf(file):
    require((file.filename or "").lower().endswith(".pdf") and file.content_type == "application/pdf",
            "Select a PDF file.", 415)
    data = file.file.read(MAX_PDF + 1)
    require(len(data) <= MAX_PDF, "PDF exceeds 20 MB.", 413)
    require(data.startswith(b"%PDF-") and data.rstrip().endswith(b"%%EOF"), "Invalid PDF.", 422)
    try:
        reader = PdfReader(BytesIO(data), strict=True)
        if reader.is_encrypted or not len(reader.pages):
            raise ValueError()
        root = reader.root_object
        if any(key in root for key in ("/OpenAction", "/AA")) or any(
            key in root.get("/Names", {}) for key in ("/JavaScript", "/EmbeddedFiles")
        ):
            raise ValueError()
    except Exception as exc:
        raise HTTPException(422, "Upload a readable, unencrypted PDF without automatic actions.") from exc
    return data


@router.post("/activities/{aid}/submit")
def submit(aid: int, file: UploadFile, p=Depends(get_current_student), db=database):
    data = read_pdf(file)
    serialize_writes(db, "schedule")
    task = visible(db, p.user).filter_by(id=aid, kind="Assignment").first()
    require(task and task.slot_id)
    require(task.day >= campus_today(), "Deadline passed (India time).", 409)
    entry = db.query(Submission).filter_by(activity_id=aid, student_id=p.id).first()
    if not entry:
        entry = Submission(activity_id=aid, student_id=p.id, body="")
        db.add(entry)
    require(entry.grade is None, "Graded work is locked", 409)
    entry.submitted = datetime.utcnow()
    db.flush()
    document = db.get(AssignmentPDF, entry.id)
    if document is None:
        db.add(AssignmentPDF(submission_id=entry.id, content=data))
    else:
        document.content = data
    return finish(db, p.user, "ASSIGNMENT_SUBMIT", entry, "PDF submitted successfully")


@router.get("/submissions/{sid}/pdf")
def submission_pdf(sid: int, u=actor, db=database):
    entry = db.get(Submission, sid)
    require(entry, "Submission unavailable", 404)
    own = u.role == UserRole.STUDENT and u.student_profile and u.student_profile.id == entry.student_id
    if not own:
        require(u.role == UserRole.FACULTY and office(db, u) == "FACULTY")
        task = db.get(Activity, entry.activity_id)
        require(task and task.kind == "Assignment" and task.slot_id
                and assigned_slots(db, u).filter_by(id=task.slot_id).first())
    document = db.get(AssignmentPDF, sid)
    require(document, "No PDF submitted", 404)
    return Response(document.content, media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="submission-{sid}.pdf"',
        "Cache-Control": "private, no-store", "Content-Security-Policy": "sandbox",
    })


class Grade(Input):
    grade: int = Field(ge=0)
    feedback: str = Field(min_length=2, max_length=1200)


@router.put("/submissions/{sid}")
def evaluate(sid: int, body: Grade, u=actor, db=database):
    require(u.role != UserRole.STUDENT)
    serialize_writes(db, "schedule")
    entry = db.get(Submission, sid)
    require(entry)
    task = visible(db, u).filter_by(id=entry.activity_id, kind="Assignment").first()
    require(task)
    require(body.grade <= task.maximum, "Exceeds assignment maximum", 422)
    entry.grade, entry.feedback = body.grade, body.feedback
    db.add(
        Notification(
            user_id=db.get(Student, entry.student_id).user_id,
            content=f"Feedback available for {task.title}",
        )
    )
    return finish(db, u, "GRADE_ASSIGNMENT", entry, "Feedback published")


@router.get("/desk")
def desk(u=actor, db=database):
    role = office(db, u)
    student = u.role == UserRole.STUDENT
    q = (
        db.query(Request, User.username)
        .join(User, Request.owner == User.id)
        .filter(or_(Request.owner == u.id, reviewers(db, u)))
    )
    requests = [
        dict(
            id=x.id,
            kind=x.kind,
            detail=x.detail,
            start=x.start,
            end=x.end,
            owner=name,
            mine=x.owner == u.id,
            state=x.state,
            response=x.response,
            department=x.department,
        )
        for x, name in q.order_by(Request.id.desc())
    ]
    activities = visible(db, u).order_by(Activity.day.desc()).all()
    work = (
        db.query(Submission, Student.enrollment_number, AssignmentPDF.submission_id)
        .join(Student, Student.id == Submission.student_id)
        .outerjoin(AssignmentPDF, AssignmentPDF.submission_id == Submission.id)
        .filter(Submission.activity_id.in_([x.id for x in activities]))
    )
    if student:
        work = work.filter(Submission.student_id == u.student_profile.id)
    submissions = {}
    for row, name, pdf_id in work:
        submissions.setdefault(row.activity_id, []).append(
            dict(
                id=row.id,
                name=name,
                body=row.body,
                has_pdf=pdf_id is not None and (student or role == "FACULTY"),
                grade=row.grade,
                feedback=row.feedback,
            )
        )
    slots = student_slots(db, u.student_profile) if student else assigned_slots(db, u)
    options = {
        s.id: f"{s.subject_code} · Sem {s.semester} {s.section} · {s.day_of_week} P{s.period_number}"
        for s in slots
    }
    return dict(
        office=role,
        requests=requests,
        request_types=student_kinds if student else staff_kinds,
        classes=options,
        types=list(teaching if role in ("FACULTY", "ADMIN") else ())
        + list(events if role in (*admins, "EXAM_CELL") else ()),
        activities=[
            dict(
                id=x.id,
                title=x.title,
                day=x.day,
                detail=x.detail,
                kind=x.kind,
                scope=options.get(x.slot_id, "Campus"),
                maximum=x.maximum,
                closed=x.day < campus_today(),
                work=submissions.get(x.id, []),
            )
            for x in activities
        ],
    )


@router.get("/sessions")
def sessions(u=actor, token=Depends(oauth2_scheme), db=database):
    current = decode_access_token(token).get("jti")
    return [
        dict(
            id=r.token_id,
            created=r.created,
            expires=r.expires,
            current=r.token_id == current,
        )
        for r in db.query(SessionRecord)
        .filter(
            SessionRecord.user_id == u.id,
            SessionRecord.revoked == False,
            SessionRecord.expires > datetime.utcnow(),
        )
        .order_by(SessionRecord.created.desc())
    ]


@router.delete("/sessions/{sid}")
def revoke(sid: str, u=actor, token=Depends(oauth2_scheme), db=database):
    key = decode_access_token(token).get("jti") if sid == "current" else sid
    session = db.query(SessionRecord).filter_by(token_id=key, user_id=u.id).first()
    require(session)
    session.revoked = True
    return finish(db, u, "REVOKE_SESSION", session, "Session revoked")


@router.get("/insights")
def insights(u=actor, db=database):
    role = office(db, u)
    require(role in (*admins, "HOD"))
    workload = (
        db.query(Faculty.full_name, Faculty.employee_id, func.count(TimetableSlot.id))
        .join(TimetableSlot)
        .group_by(Faculty.id, Faculty.full_name, Faculty.employee_id)
    )
    people = db.query(
        Student.branch,
        Student.current_semester,
        Student.section,
        func.count(Student.id),
    ).group_by(Student.branch, Student.current_semester, Student.section)
    if role == "HOD":
        branch = db.get(Office, u.id).department
        workload = workload.filter(TimetableSlot.branch == branch)
        people = people.filter(Student.branch == branch)
    result = {
        "Teaching periods per week": [
            dict(Faculty=f, Employee=e, Periods=n) for f, e, n in workload
        ],
        "Enrolment by class": [
            dict(Department=b, Semester=s, Section=c, Students=n)
            for b, s, c, n in people
        ],
    }
    if role in admins:
        result["Email delivery"] = [
            dict(Status=s, Messages=n)
            for s, n in db.query(EmailLog.status, func.count()).group_by(
                EmailLog.status
            )
        ]
        result["Recent account activity"] = [
            dict(Account=name, Action=a.action, Date=a.created_at)
            for a, name in db.query(AuditLog, User.username)
            .join(User, AuditLog.actor_id == User.id)
            .order_by(AuditLog.id.desc())
            .limit(50)
        ]
    if role == "SUPER_ADMIN":
        result["Staff permissions"] = [
            dict(Account=name, Office=o.name, Department=o.department)
            for o, name in db.query(Office, User.username).join(User)
        ]
    return result


@router.get("/promotion/{slot_id}")
def preview(slot_id: int, u=actor, db=database):
    require(u.role == UserRole.ADMIN)
    slot = db.get(TimetableSlot, slot_id)
    require(slot, "Class not found", 404)
    return [p.enrollment_number for p in roster(db, slot)]


@router.get("/directory")
def page(
    collection: Literal["classes", "people"],
    list_page: int = Query(1, ge=1),
    list_search: str = Query("", max_length=100),
    filter_field: str = "",
    filter_value: str = "",
    format: str = "",
    u=actor,
    db=database,
):
    require(u.role == UserRole.ADMIN)
    from app.api.routes.campus_management import csv_response
    from sqlalchemy import literal

    if collection == "classes":
        t = TimetableSlot
        query = (
            db.query(
                t.id,
                t.subject_name.label("subject"),
                t.branch,
                t.section,
                t.semester,
                Faculty.full_name.label("faculty"),
                t.day_of_week.label("day"),
                t.start_time.label("time"),
                t.end_time.label("end"),
                t.room_number.label("room"),
                t.period_number.label("period"),
                t.faculty_id,
                t.subject_id,
                t.subject_code,
                Semester.academic_year,
            )
            .select_from(t)
            .join(Faculty, Faculty.id == t.faculty_id)
            .join(Subject, Subject.id == t.subject_id)
            .join(Semester, Semester.id == Subject.semester_id)
        )
    else:
        query = (
            db.query(
                Student.id.label("id"),
                Student.full_name.label("name"),
                Student.enrollment_number.label("campus_id"),
                User.is_active.label("active"),
                Student.section.label("section"),
                Student.branch.label("branch"),
            )
            .join(User)
            .union_all(
                db.query(
                    Faculty.id,
                    Faculty.full_name,
                    Faculty.employee_id,
                    User.is_active,
                    literal("Staff"),
                    Faculty.department,
                ).join(User)
            )
        )
    src = query.subquery()
    q = db.query(src)
    if list_search:
        q = q.filter(
            or_(
                *(
                    col.icontains(list_search, autoescape=True)
                    for col in src.c
                    if col.name
                    in (
                        "name",
                        "campus_id",
                        "faculty",
                        "branch",
                        "subject",
                        "subject_code",
                        "day",
                        "room",
                    )
                )
            )
        )
    if filter_field == "section":
        q = q.filter(src.c.section == filter_value)
    q = q.order_by(src.c.id.desc(), src.c.section)
    if format == "csv":
        return csv_response(collection + ".csv", list(src.c.keys()), q.yield_per(300))
    return dict(
        items=[dict(row._mapping) for row in q.offset((list_page - 1) * 15).limit(15)],
        total=q.count(),
        facets={
            "section": sorted(s for (s,) in db.query(src.c.section).distinct() if s)
        },
    )


class BatchSetup(Input):
    branch: str
    section: str
    admission_year: int = Field(ge=1990, le=2100)
    semester: int = Field(ge=1, le=12)
    year: int = Field(ge=1990, le=2100)
    fee: int = Field(ge=0, le=10000000, default=0)
    confirm: list[int] | None = None


@router.post("/batch")
def batch(body: BatchSetup, u=actor, db=database):
    from app.models.all_models import Registration, Fee
    from app.models.services import TermChoice
    from app.core.cohorts import normalize_section
    from uuid import uuid4

    require(u.role == UserRole.ADMIN)
    serialize_writes(db, "accounts")
    serialize_writes(db, "schedule")
    try:
        branch, section = normalize_branch(body.branch), normalize_section(body.section)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    year = f"{body.year}-{body.year + 1}"
    people = (
        db.query(Student)
        .join(User)
        .filter(
            User.is_active,
            Student.current_semester == body.semester,
            Student.admission_year == body.admission_year,
            Student.branch == branch,
            Student.section == section,
        )
        .order_by(Student.id)
        .with_for_update()
        .all()
    )
    require(people, "No active students in this intake, semester and section", 409)
    term = (
        db.query(Semester)
        .filter_by(academic_year=year, semester_number=body.semester)
        .first()
    )
    ids = [s.id for s in people]
    existing = (
        db.query(Registration)
        .join(Semester)
        .filter(
            Registration.student_id.in_(ids), Semester.semester_number == body.semester
        )
        .all()
    )
    require(
        not any(not term or r.semester_id != term.id for r in existing),
        "Registration exists in another year. Review individually.",
        409,
    )
    if body.confirm is None:
        return dict(ids=ids, names=[s.enrollment_number for s in people], year=year)
    require(ids == body.confirm, "Roster changed. Preview again.", 409)
    if not term:
        term = Semester(academic_year=year, semester_number=body.semester)
        db.add(term)
        db.flush()
    assigned = {r.student_id for r in existing}
    billed = {s for (s,) in db.query(Fee.student_id).filter_by(semester_id=term.id)}
    for person in people:
        if person.id not in assigned:
            db.add(
                Registration(
                    student_id=person.id,
                    semester_id=term.id,
                    registration_number="REG-" + uuid4().hex,
                    academic_year=year,
                )
            )
        db.merge(
            TermChoice(student_id=person.id, number=body.semester, term_id=term.id)
        )
        if body.fee and person.id not in billed:
            db.add(
                Fee(
                    student_id=person.id,
                    semester_id=term.id,
                    total_fee=body.fee,
                    amount_paid=0,
                    fee_heads={"Tuition": str(body.fee)},
                )
            )
    return finish(
        db,
        u,
        "BATCH_REGISTER",
        term,
        f"Assigned {len(ids)} students. Existing bills preserved.",
    )


class ScheduleFile(Input):
    content: str = Field(max_length=150000)
    confirm: bool = False


@router.post("/schedule")
def schedule(body: ScheduleFile, u=actor, db=database):
    import csv, io
    from pydantic import ValidationError
    from app.api.routes.campus_management import save_class, ScheduleRequest

    require(u.role == UserRole.ADMIN)
    reader = csv.DictReader(io.StringIO(body.content.lstrip("\ufeff")))
    names = [
        "employee_id",
        "subject_code",
        "section",
        "day",
        "period",
        "start",
        "end",
        "room",
    ]
    require(reader.fieldnames == names, "Required headers " + ",".join(names), 422)
    serialize_writes(db, "schedule")
    count = 0
    for n, r in enumerate(reader, 2):
        require(
            n <= 301 and all(r.get(k) for k in names) and None not in r,
            "Invalid row or over 300 classes",
            422,
        )
        staff = (
            db.query(Faculty).filter_by(employee_id=r["employee_id"].strip()).first()
        )
        course = (
            db.query(Subject)
            .filter_by(subject_code=r["subject_code"].strip().upper())
            .first()
        )
        require(staff and course, f"Row {n} has an unknown employee or course", 422)
        try:
            obj = ScheduleRequest(
                faculty_id=staff.id,
                subject_id=course.id,
                subject_name=course.subject_name,
                branch=course.branch,
                semester=course.semester.semester_number,
                academic_year=course.semester.academic_year,
                **{k: v.strip() for k, v in r.items() if k != "employee_id"},
            )
            save_class(obj, u, db, commit=False)
        except ValidationError as exc:
            raise HTTPException(422, f"Row {n} · " + exc.errors()[0]["msg"])
        except HTTPException as exc:
            raise HTTPException(exc.status_code, f"Row {n} · {exc.detail}")
        count += 1
    require(count, "Empty CSV", 422)
    if body.confirm:
        db.commit()
    else:
        db.rollback()
    return dict(
        message=f"{count} classes " + ("imported" if body.confirm else "validated")
    )


@router.get("/id-card")
def identity(p=Depends(get_current_student)):
    from reportlab.graphics.barcode.qr import QrCodeWidget
    from reportlab.graphics.shapes import Drawing
    from reportlab.graphics import renderPDF
    from reportlab.pdfgen import canvas
    from io import BytesIO
    from fastapi.responses import Response
    from app.core.pdf_reports import CAMPUS_NAME
    from app.core.config import settings
    from jose import jwt
    from datetime import timedelta, timezone

    code = jwt.encode(
        dict(card=p.id, exp=datetime.now(timezone.utc) + timedelta(days=30)),
        settings.SECRET_KEY,
        algorithm="HS256",
    )
    buf = BytesIO()
    from app.core.pdf_reports import letterhead, A4

    c = canvas.Canvas(buf, pagesize=A4)
    letterhead(c)
    c.translate(65, 440)
    c.setFillColorRGB(0.06, 0.21, 0.36)
    c.roundRect(0, 0, 460, 192, 10)
    for i, t in enumerate(
        [
            "Student identity",
            p.full_name,
            p.enrollment_number,
            p.branch,
            f"Semester {p.current_semester}  /  Section {p.section}",
            "Verify within 30 days of " + str(date.today()),
        ]
    ):
        c.setFont(
            "Helvetica-Bold" if i in (1, 2) else "Helvetica",
            min(12, 250 / max(1, len(t)) * 1.5),
        )
        c.drawString(18, 155 - 24 * i, t)
    d = Drawing(155, 155)
    d.add(QrCodeWidget(code, barWidth=155, barHeight=155))
    renderPDF.draw(d, c, 295, 10)
    c.save()
    return Response(buf.getvalue(), media_type="application/pdf")


class CardCode(Input):
    code: str = Field(max_length=600)


@router.post("/verify-card")
def verify_card(body: CardCode, u=actor, db=database):
    from jose import jwt, JWTError
    from app.core.config import settings

    require(u.role != UserRole.STUDENT)
    try:
        data = jwt.decode(
            body.code,
            settings.SECRET_KEY,
            algorithms=["HS256"],
            options={"require_exp": True},
        )
        sid = data["card"]
    except (JWTError, KeyError):
        raise HTTPException(422, "Invalid or expired card")
    s = db.get(Student, sid)
    require(s and s.user.is_active, "Inactive account", 409)
    return dict(
        message=f"Active · {s.full_name} · {s.enrollment_number} · {s.branch} · {s.section}"
    )
