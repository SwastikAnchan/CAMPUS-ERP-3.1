from collections import defaultdict
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_CEILING
from io import BytesIO, StringIO
from typing import Literal
from uuid import uuid4
import csv
import math
import secrets
import zipfile

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import func
from app.api.routes.faculty_portal import (
    assigned_slots,
    branch_key,
    cohort_matches,
)
from app.api.routes.campus_management import csv_response
from app.core.accounts import create_account
from app.core.audit import audit
from app.core.dependencies import get_current_student, get_current_user, require_role
from app.core.email_delivery import enqueue
from app.core.exams import Formula, Rules, calculate, gpa, maxima, rules, value
from app.core.pdf_reports import pdf_report
from app.core.security import get_password_hash
from app.db.database import get_db, serialize_writes, SessionLocal
from app.models.all_models import (
    Attendance,
    AttendanceResetEvent,
    Student,
    Subject,
    Semester,
    TimetableSlot,
    User,
    Faculty,
    Fee,
    StudentApplication,
)
from app.models.exams import Score, Policy, Release, Card, Condonation, Notification
from app.models.nmam_cse import NMAMCSEFacultyProfile
from app.schemas.auth import RegisterRequest
from app.utils.enums import UserRole, AttendanceStatus

router = APIRouter()
admin = Depends(require_role([UserRole.ADMIN]))
staff = Depends(require_role([UserRole.ADMIN, UserRole.FACULTY]))
student = Depends(get_current_student)
database = Depends(get_db)


def subject_config(subject, r):
    if subject.formula:
        f = Formula.model_validate(subject.formula)
        if f.tasks == [10, 10, 10]:
            f.tasks = [4, 4, 2]
        if f.practical != [50]:
            return f
    else:
        f = r.default
    from sqlalchemy.orm import object_session

    db = object_session(subject)
    if (
        subject.course_type in ("LAB", "IPCC_PBL")
        and db
        and db.query(Score.id)
        .filter(
            Score.subject_id == subject.id,
            Score.code.in_(["PBL1", "EXP1", "EXP2", "EXP3", "EXP4", "EXP5"]),
        )
        .first()
    ):
        return f.model_copy(update={"practical": [50]})
    return (
        f.model_copy(update={"practical": [30, 10, 10]}) if f.practical == [50] else f
    )


def config(subject, r):
    f = subject_config(subject, r)
    return dict(
        id=subject.id,
        code=subject.subject_code,
        name=subject.subject_name,
        kind=subject.course_type,
        formula=f,
        limits=maxima(subject.course_type, f, r),
    )


@router.get("/settings")
def settings(user=admin, db=database):
    r = rules(db)
    return dict(
        rules=r,
        subjects=[
            config(s, r) for s in db.query(Subject).order_by(Subject.subject_code)
        ],
        faculty=[
            dict(id=f.id, name=f.full_name)
            for f in db.query(Faculty)
            .join(NMAMCSEFacultyProfile)
            .join(User, User.id == Faculty.user_id)
            .filter(NMAMCSEFacultyProfile.directory_only, User.is_active == False)
        ],
    )


class Setup(BaseModel):
    kind: Literal["THEORY", "LAB", "IPCC_PBL", "CIE_ONLY"]
    formula: Formula


def check_existing(db, s, r, f, kind):
    limits = maxima(kind, f, r)
    for row in db.query(Score).filter_by(subject_id=s.id):
        if row.legacy_id or row.status == "NOT_ENTERED":
            continue
        if row.code not in limits or row.maximum != limits[row.code]:
            raise HTTPException(
                409,
                f"{s.subject_code} has recorded {row.code} scores. Clear the component before changing its maximum or removing it.",
            )


@router.put("/settings/{sid}")
def setup(sid: int, body: Setup, user=admin, db=database):
    serialize_writes(db, "schedule")
    s = db.get(Subject, sid)
    if not s:
        raise HTTPException(404, "Unknown subject")
    from app.models.academic import Review
    from app.models.academic import Lab

    if (
        body.kind not in ("IPCC_PBL", "LAB")
        and db.query(Lab)
        .join(TimetableSlot, Lab.slot == TimetableSlot.id)
        .filter(TimetableSlot.subject_id == sid)
        .first()
    ):
        raise HTTPException(409, "This course has lab allocations")
    if db.query(Review).filter(Review.subject == sid, Review.state != "Draft").first():
        raise HTTPException(
            409, "Return the subject to draft before changing its formula"
        )
    check_existing(db, s, rules(db), body.formula, body.kind)
    s.course_type = body.kind
    s.formula = body.formula.model_dump()
    audit(db, user.id, "SUBJECT_FORMULA", "subject", s.id, settings=body.model_dump())
    db.commit()
    return {"message": "Subject formula saved"}


@router.put("/settings")
def policy(body: Rules, user=admin, db=database):
    serialize_writes(db, "schedule")
    if (
        body.attendance,
        body.condone,
        body.cie,
        body.theory,
        body.practical,
        body.see_raw,
        body.see,
    ) != (85, 10, 50, 30, 20, 100, 50):
        raise HTTPException(422, "Use the NMAMIT scheme thresholds and maxima")
    for s in db.query(Subject):
        check_existing(db, s, body, subject_config(s, body), s.course_type)
    for row in db.query(Score).filter_by(code="SEE", status="ENTERED"):
        row.scaled = row.score * body.see / row.maximum
    db.get(Policy, 1).rules = body.model_dump(mode="json")
    audit(
        db, user.id, "EXAM_POLICY", "policy", 1, settings=body.model_dump(mode="json")
    )
    db.commit()
    return {"message": "Exam rules saved"}


from app.api.routes.faculty_portal import student_section_for_slot
from app.core.campus import office, in_term, student_slots, lecture_visible


def exam_access(user=staff, db=database):
    if office(db, user) != "EXAM_CELL":
        raise HTTPException(403, "Exam cell permission required")
    return user


exam_manager = Depends(exam_access)


def exam_slots(db, user):
    if office(db, user) == "EXAM_CELL":
        return db.query(TimetableSlot)
    if office(db, user) == "HOD":
        from app.models.services import Office

        return db.query(TimetableSlot).filter_by(
            branch=db.get(Office, user.id).department
        )
    return assigned_slots(db, user)


def slot_for(db, user, slot_id):
    slot = exam_slots(db, user).filter_by(id=slot_id).first()
    if not slot:
        raise HTTPException(403, "Class outside your assignments")
    return slot


def roster(db, slot):
    return (
        db.query(Student)
        .join(User)
        .filter(
            User.is_active.is_(True),
            lecture_visible(slot.id, Student.id),
            Student.current_semester == slot.semester,
            in_term(db.get(Subject, slot.subject_id).semester_id, slot.semester),
            branch_key(Student.branch) == branch_key(slot.branch),
            student_section_for_slot(slot),
        )
        .order_by(Student.enrollment_number)
        .all()
    )


def cohort_id(db, slot):
    return (
        f"{db.get(Subject, slot.subject_id).semester_id}|{slot.branch}|{slot.section}"
    )


@router.get("/classes")
def classes(user=staff, db=database):
    items = {}
    terms = dict(db.query(Subject.id, Semester.academic_year).join(Semester).all())
    for t in exam_slots(db, user).order_by(TimetableSlot.id):
        items.setdefault(
            (t.subject_id, t.section, t.branch),
            dict(
                id=t.id,
                semester=t.semester,
                section=t.section,
                branch=t.branch,
                subject_id=t.subject_id,
                label=f"{terms.get(t.subject_id)} · {t.semester} · {t.branch} · {t.section} · {t.subject_code} {t.subject_name}",
            ),
        )
    return list(items.values())


def academic_data(db, people, subjects, public=False, show_see=True, locked_subjects=None):
    ids = [p.id for p in people]
    keys = [s.id for s in subjects]
    scores = defaultdict(dict)
    query = db.query(Score).filter(
        Score.student_id.in_(ids), Score.subject_id.in_(keys)
    )
    if public:
        from app.core.exams import visible_internal_scores
        query = query.filter(visible_internal_scores(locked_subjects if len(ids) == 1 else None))
    elif not show_see:
        query = query.filter(Score.code != "SEE")
    for row in query:
        scores[row.student_id, row.subject_id][row.code] = row
    counts = defaultdict(lambda: [0, 0])
    attendance = db.query(
        Attendance.student_id, Attendance.subject_id, Attendance.status, func.count()
    ).filter(Attendance.student_id.in_(ids), Attendance.subject_id.in_(keys))
    reset = (
        db.query(AttendanceResetEvent)
        .order_by(AttendanceResetEvent.created_at.desc())
        .first()
    )
    if reset and people:
        current = [
            s.id
            for s in subjects
            if s.semester.semester_number == people[0].current_semester
        ]
        attendance = attendance.filter(
            (~Attendance.subject_id.in_(current))
            | (Attendance.date >= reset.effective_date)
        )
    for a, b, status, n in attendance.group_by(
        Attendance.student_id, Attendance.subject_id, Attendance.status
    ):
        counts[a, b][1] += n
        if status == AttendanceStatus.PRESENT:
            counts[a, b][0] += n
    requests = {
        (c.student_id, c.subject_id): c
        for c in db.query(Condonation).filter(
            Condonation.student_id.in_(ids), Condonation.subject_id.in_(keys)
        )
    }
    r = rules(db)
    for s in subjects:
        f = subject_config(s, r)
        for p in people:
            pair = p.id, s.id
            rows = scores[pair]
            present, total = counts[pair]
            c = requests.get(pair)
            result = calculate(
                s.course_type, f, r, rows, present, total, bool(c and c.approved_by)
            )
            if public or not show_see:
                for name in ["grade", "points", "total", "reason", "see", "raw"]:
                    result.pop(name)
            planner = []
            for target in [r.attendance, r.attendance - r.condone]:
                planner.append(
                    dict(
                        target=target,
                        need=max(
                            0,
                            math.ceil(
                                (target * total - 100 * present + int(target == 75))
                                / (100 - target)
                            ),
                        ),
                        miss=max(
                            0, (100 * present - int(target == 75)) // target - total
                        ),
                    )
                )
            yield dict(
                **result,
                id=s.id,
                student_id=p.id,
                usn=p.enrollment_number,
                name=p.full_name,
                subject=s.subject_name,
                semester=s.semester.semester_number,
                code=s.subject_code,
                credits=s.credits,
                see_maximum=None if s.course_type == "CIE_ONLY" else r.see_raw,
                kind=s.course_type,
                planner=planner,
                request=c.reason if c and (public or not show_see) else None,
                scores={
                    code: dict(
                        score=value(row.score),
                        status=row.status,
                        maximum=value(row.maximum),
                        published=row.published,
                        locked=row.locked,
                    )
                    for code, row in rows.items()
                },
            )


def published_work(db, p, term=None, include_review=False):
    # Only the signed-in student's active timetable, including assigned shared electives.
    # Component locks alone do not constitute a submitted sheet.
    reviews = {}
    if include_review:
        from app.models.academic import Review
        from sqlalchemy import and_
        slots = student_slots(db, p).with_entities(
            TimetableSlot.subject_id, TimetableSlot.section
        ).distinct().subquery()
        reviews = dict(db.query(Review.subject, Review.state).join(
            slots, and_(Review.subject == slots.c.subject_id, Review.section == slots.c.section)
        ).filter(Review.state.in_(["Submitted", "Approved"])).all())
    active = student_slots(db, p).with_entities(TimetableSlot.subject_id)
    saved = db.query(Score.subject_id).filter(
        Score.student_id == p.id, Score.published, Score.code != "SEE"
    )
    history = db.query(Attendance.subject_id).filter_by(student_id=p.id)
    subjects = (
        db.query(Subject)
        .join(Semester)
        .filter(Subject.id.in_(active.union(saved, history).statement))
    )
    if term:
        subjects = subjects.filter(Semester.semester_number == term)
    rows = list(
        academic_data(
            db,
            [p],
            subjects.order_by(
                Semester.semester_number.desc(), Subject.subject_code
            ).all(),
            public=True, locked_subjects=active.statement if include_review else None,
        )
    )
    for row in rows:
        stage = "Published" if row["scores"] else "Pending"
        if any(mark["locked"] and not mark["published"] for mark in row["scores"].values()):
            stage = "FacultyLocked"
        row["cie_review"] = reviews.get(row["id"]) or stage
    return rows


@router.get("/mine")
def mine(p=student, db=database):
    return published_work(db, p, include_review=True)


@router.get("/sheet/{slot_id}")
def sheet(slot_id: int, user=staff, db=database):
    t = slot_for(db, user, slot_id)
    s = db.get(Subject, t.subject_id)
    r = rules(db)
    cfg = config(s, r)
    if not cfg["formula"].mse3:
        cfg["limits"].pop("MSE3", None)
    is_admin = office(db, user) == "EXAM_CELL"
    if office(db, user) == "EXAM_CELL":
        cfg["limits"] = {k: v for k, v in cfg["limits"].items() if k == "SEE"}
    if not is_admin:
        cfg["limits"].pop("SEE", None)
    rows = list(academic_data(db, roster(db, t), [s], show_see=is_admin))
    if office(db, user) != "HOD":
        for row in rows:
            row["request"] = None
    stats = {}
    for code, maximum in cfg["limits"].items():
        entries = [
            row["scores"][code]
            for row in rows
            if code in row["scores"] and row["scores"][code]["status"] != "NOT_ENTERED"
        ]
        values = [
            (entry["score"] or 0) * maximum / entry["maximum"] for entry in entries
        ]
        minimum = (
            r.see_min / r.see
            if code == "SEE"
            else r.internal_min / r.internal
            if s.course_type == "CIE_ONLY"
            else r.cie_min / r.cie
        )
        if values:
            stats[code] = dict(
                average=round(sum(values) / len(values), 2),
                highest=max(values),
                lowest=min(values),
                below=sum(v < maximum * minimum for v in values),
            )
    from app.api.routes.academic import stage

    return dict(**cfg, rows=rows, stats=stats, review=stage(db, t))


class Batch(BaseModel):
    code: str
    action: Literal["save", "publish", "withdraw", "lock", "unlock"] = "save"
    rows: list[dict] = Field(min_length=1, max_length=1000)


def save(db, user, slot_id, body):
    serialize_writes(db, "schedule")
    t = slot_for(db, user, slot_id)
    release = latest(db, t)
    if release and release.state in ("Published", "Verified"):
        raise HTTPException(
            409,
            "Return this cohort to draft before editing scores or publication flags.",
        )
    code = body.code
    from app.api.routes.academic import stage, check_lock

    if code == "SEE":
        if office(db, user) != "EXAM_CELL":
            raise HTTPException(403, "Examination Cell only")
        check_lock(db, t)
    else:
        if office(db, user) != "FACULTY":
            raise HTTPException(403, "Assigned faculty only")
        if stage(db, t)["state"] != "Draft":
            raise HTTPException(409, "Return the CIE sheet to draft first")
        if body.action in ("publish", "withdraw"):
            raise HTTPException(403, "Submit CIE for department review instead")
    r = rules(db)
    s = db.get(Subject, t.subject_id)
    if code == "MSE3" and not subject_config(s, r).mse3:
        raise HTTPException(422, "Third MSE is disabled")
    maximum = config(s, r)["limits"].get(code)
    if not maximum or code == "SEE" and body.action in ("publish", "withdraw"):
        raise HTTPException(422, "Invalid component action")
    people = {p.enrollment_number.casefold(): p for p in roster(db, t)}
    records = {
        row.student_id: row
        for row in db.query(Score)
        .filter_by(subject_id=s.id, code=code)
        .filter(Score.student_id.in_([p.id for p in people.values()]))
    }
    seen = set()
    errors = []
    for number, item in enumerate(body.rows, 2):
        usn = str(item.get("usn", "")).strip().casefold()
        p = people.get(usn)
        if not p or usn in seen:
            errors.append(f"Row {number}: unknown or duplicate USN")
            continue
        seen.add(usn)
        row = records.get(p.id)
        if body.action == "save":
            if row and row.locked:
                raise HTTPException(409, f"Row {number}: locked")
            raw = str(item.get("score", "")).strip().upper()
            status = raw if raw in ("ABSENT", "NOT_ENTERED") else "ENTERED"
            try:
                score = Decimal(raw) if status == "ENTERED" else None
                if score is not None and (
                    not score.is_finite()
                    or not 0 <= score <= maximum
                    or score.as_tuple().exponent < -4
                ):
                    raise ValueError()
            except (InvalidOperation, ValueError):
                errors.append(
                    f"Row {number}: enter 0–{maximum} (up to four decimals), ABSENT or NOT_ENTERED"
                )
                continue
            if not row:
                row = Score(student_id=p.id, subject_id=s.id, code=code)
                db.add(row)
            before = value(row.score)
            row.maximum = maximum
            row.score = score
            row.status = status
            row.published = False
            row.scaled = (
                (score * r.see / maximum)
                if code == "SEE" and score is not None
                else None
            )
            audit(
                db,
                user.id,
                "SCORE_SAVE",
                "student",
                p.id,
                subject=s.id,
                code=code,
                before=before,
                after=raw,
            )
        else:
            if not row or row.status == "NOT_ENTERED":
                continue
            if body.action in ("lock", "unlock"):
                row.locked = body.action == "lock"
            else:
                row.published = body.action == "publish"
            audit(
                db, user.id, "SCORE_" + body.action.upper(), "score", row.id, code=code
            )
    if errors:
        raise HTTPException(422, " · ".join(errors))
    db.commit()
    return {"message": "Component updated"}


@router.post("/sheet/{slot_id}")
def save_sheet(slot_id: int, body: Batch, user=staff, db=database):
    return save(db, user, slot_id, body)


def read_table(file, columns):
    data = file.file.read(2000001)
    if len(data) > 2000000:
        raise HTTPException(413, "Maximum file size is 2 MB")
    try:
        if (file.filename or "").lower().endswith(".xlsx"):
            from openpyxl import load_workbook

            with zipfile.ZipFile(BytesIO(data)) as archive:
                if sum(info.file_size for info in archive.infolist()) > 12000000:
                    raise ValueError()
            book = load_workbook(BytesIO(data), read_only=True, keep_links=False)
            reader = book.active.iter_rows(
                values_only=True, max_row=1002, max_col=len(columns) + 1
            )
        else:
            reader = csv.reader(StringIO(data.decode("utf-8-sig")), strict=True)
        header = [str(x).strip().lower() for x in next(reader) if x is not None]
        if header != columns:
            raise ValueError()
        rows = []
        for values in reader:
            if not any(v is not None and v != "" for v in values):
                continue
            if any(v is not None for v in values[len(columns) :]) or len(rows) >= 1000:
                raise ValueError()
            rows.append(dict(zip(header, values)))
        if not rows:
            raise ValueError()
        return rows
    except Exception as exc:
        raise HTTPException(
            422, "Use CSV or XLSX with up to 1000 rows and headers " + ",".join(columns)
        ) from exc


@router.post("/upload/{slot_id}/{code}")
def upload(slot_id: int, code: str, file: UploadFile, user=staff, db=database):
    return save(
        db, user, slot_id, Batch(code=code, rows=read_table(file, ["usn", "score"]))
    )


@router.get("/template/{slot_id}")
def template(slot_id: int, user=staff, db=database):
    return csv_response(
        "scores.csv",
        ["usn", "score"],
        [(p.enrollment_number, "") for p in roster(db, slot_for(db, user, slot_id))],
    )


def snapshot(db, t):
    people = roster(db, t)
    term = db.get(Subject, t.subject_id).semester_id
    ids = db.query(TimetableSlot.subject_id).filter(
        cohort_matches(t.branch, t.semester, t.section)
    )
    subjects = (
        db.query(Subject)
        .filter(Subject.semester_id == term, Subject.id.in_(ids.statement))
        .order_by(Subject.id)
        .all()
    )
    grouped = defaultdict(list)
    weighted = rules(db).credit_weighted
    for row in academic_data(db, people, subjects):
        grouped[row["student_id"]].append(row)
    return {
        sid: dict(rows=rows, sgpa=gpa(rows, weighted), weighted=weighted)
        for sid, rows in grouped.items()
    }


def latest(db, t):
    return (
        db.query(Release)
        .filter_by(cohort=cohort_id(db, t))
        .order_by(Release.version.desc())
        .first()
    )


def cards(db, rel):
    return db.query(Card).filter_by(release_id=rel.id).all()


@router.get("/review/{slot_id}")
def review(slot_id: int, user=exam_manager, db=database):
    t = slot_for(db, user, slot_id)
    rel = latest(db, t)
    data = (
        {c.student_id: c.data for c in cards(db, rel)}
        if rel and rel.state in ("Published", "Verified")
        else snapshot(db, t)
    )
    return dict(
        state=rel.state if rel else "Draft",
        version=rel.version if rel else 0,
        scheduled=rel.scheduled if rel else None,
        students=list(data.values()),
    )


def notify(db, p, key, message, email=True):
    db.add(Notification(user_id=p.user_id, content=message))
    if email:
        enqueue(db, key, p.email, "CampusERP academic update", message)


def publish(db, rel, t, actor):
    from app.api.routes.academic import check_cohort

    check_cohort(db, t)
    current = snapshot(db, t)
    stored = cards(db, rel)
    if (
        rel.cohort != cohort_id(db, t)
        or not current
        or current != {c.student_id: c.data for c in stored}
    ):
        raise HTTPException(
            409, "Records changed after verification. Return to Draft and verify again."
        )
    rel.state = "Published"
    rel.scheduled = None
    db.flush()
    for card in stored:
        person = db.get(Student, card.student_id)
        refresh_standing(db, person)
        label = "revised" if rel.version > 1 else "published"
        notify(
            db,
            person,
            "results:" + card.ref,
            f"Semester {t.semester} results {label} (version {rel.version}). Open Results to view your grade card.",
        )
    audit(db, actor, "RESULT_PUBLISH", "release", rel.id, version=rel.version)


class Transition(BaseModel):
    action: Literal["verify", "publish", "draft", "unpublish", "schedule"]
    at: datetime | None = None


@router.post("/review/{slot_id}")
def transition(slot_id: int, body: Transition, user=exam_manager, db=database):
    serialize_writes(db, "schedule")
    t = slot_for(db, user, slot_id)
    rel = latest(db, t)
    state = rel.state if rel else "Draft"
    if body.action == "verify" and state == "Draft":
        from app.api.routes.academic import check_cohort

        check_cohort(db, t)
        data = snapshot(db, t)
        if not data:
            raise HTTPException(409, "No students in this cohort")
        for entry in data.values():
            for row in entry["rows"]:
                if not row["grade"]:
                    raise HTTPException(
                        409, f"{row['usn']} · {row['code']} · {row['reason']}"
                    )
        if not rel:
            rel = Release(
                cohort=cohort_id(db, t), version=1, slot_id=t.id, actor=user.id
            )
            db.add(rel)
        rel.state = "Verified"
        rel.slot_id = t.id
        rel.actor = user.id
        db.flush()
        for sid, entry in data.items():
            db.add(
                Card(
                    ref=str(uuid4()),
                    release_id=rel.id,
                    student_id=sid,
                    semester=t.semester,
                    data=entry,
                )
            )
    elif body.action == "draft" and state == "Verified":
        db.query(Card).filter_by(release_id=rel.id).delete()
        rel.state = "Draft"
        rel.scheduled = None
    elif body.action == "unpublish" and state == "Published":
        rel.state = "Withdrawn"
        db.flush()
        for card in cards(db, rel):
            refresh_standing(db, db.get(Student, card.student_id))
        rel = Release(
            cohort=rel.cohort,
            version=rel.version + 1,
            state="Draft",
            slot_id=t.id,
            actor=user.id,
        )
        db.add(rel)
        db.flush()
    elif body.action == "schedule" and state == "Verified":
        if (
            not body.at
            or not body.at.tzinfo
            or body.at.timestamp() <= datetime.now(timezone.utc).timestamp()
        ):
            raise HTTPException(422, "Choose a future publication time with timezone")
        rel.scheduled = body.at.astimezone(timezone.utc).replace(tzinfo=None)
        rel.actor = user.id
    elif body.action == "publish" and state == "Verified":
        publish(db, rel, t, user.id)
    else:
        raise HTTPException(409, "Invalid release transition")
    audit(
        db,
        user.id,
        "EXAM_" + body.action.upper(),
        "release",
        rel.id,
        version=rel.version,
    )
    db.commit()
    return {"message": rel.state}


def run_scheduled(sessions=SessionLocal):
    with sessions() as db:
        due = (
            db.query(Release.id)
            .filter(Release.state == "Verified", Release.scheduled <= datetime.utcnow())
            .all()
        )
        for (rid,) in due:
            serialize_writes(db, "schedule")
            rel = db.get(Release, rid)
            if (
                rel
                and rel.state == "Verified"
                and rel.scheduled
                and rel.scheduled <= datetime.utcnow()
            ):
                actor = db.get(User, rel.actor)
                t = db.get(TimetableSlot, rel.slot_id)
                try:
                    if (
                        not actor
                        or not actor.is_active
                        or office(db, actor) != "EXAM_CELL"
                        or not t
                    ):
                        raise HTTPException(409, "Review required")
                    publish(db, rel, t, actor.id)
                except HTTPException:
                    rel.scheduled = None
                    audit(db, actor.id, "PUBLICATION_BLOCKED", "release", rid)
            db.commit()


def released(db, sid):
    return (
        db.query(Card, Release)
        .join(Release)
        .filter(Card.student_id == sid, Release.state == "Published")
        .order_by(Card.semester.desc())
        .all()
    )


def refresh_standing(db, person):
    summary = transcript(db, person.id)
    person.cgpa = summary["cgpa"] or 0
    person.backlogs = len(summary["backlogs"])


def transcript(db, sid):
    data = released(db, sid)
    rows = [row for c, _ in data for row in c.data["rows"]]
    return dict(
        cgpa=gpa(rows, rules(db).credit_weighted),
        backlogs=[r["code"] for r in rows if r["grade"] in ("N", "F", "Ab")],
        cards=[
            dict(
                ref=c.ref,
                semester=c.semester,
                version=rel.version,
                sgpa=c.data["sgpa"],
                rows=[
                    {
                        k: row.get(k)
                        for k in (
                            "code",
                            "subject",
                            "cie",
                            "see_maximum",
                            "raw",
                            "see",
                            "total",
                            "grade",
                            "points",
                            "credits",
                            "reason",
                        )
                    }
                    for row in c.data["rows"]
                ],
            )
            for c, rel in data
        ],
    )


@router.get("/results")
def results(p=student, db=database):
    return transcript(db, p.id)


@router.get("/card/{ref}")
def grade_card(ref: str, user: User = Depends(get_current_user), db=database):
    q = (
        db.query(Card, Release)
        .join(Release)
        .filter(Card.ref == ref, Release.state == "Published")
    )
    if office(db, user) != "EXAM_CELL":
        q = q.join(Student, Student.id == Card.student_id).filter(
            Student.user_id == user.id
        )
    pair = q.first()
    if not pair:
        raise HTTPException(404, "Published card unavailable")
    card, rel = pair
    first = card.data["rows"][0]
    return pdf_report(
        "grade-card.pdf",
        f"Semester {card.semester} grade card"
        + (" · Revised" if rel.version > 1 else ""),
        [
            f"{first['name']} · {first['usn']} · Version {rel.version}",
            f"Reference {ref}",
            f"SGPA {card.data['sgpa']} · Current CGPA {transcript(db, card.student_id)['cgpa']}",
        ],
        [
            "Subject",
            "Credits",
            "CIE",
            "SEE raw",
            "SEE scaled",
            "Total",
            "Grade",
            "Points",
        ],
        [
            [
                row[k] if row[k] != None else "-"
                for k in (
                    "code",
                    "credits",
                    "cie",
                    "raw",
                    "see",
                    "total",
                    "grade",
                    "points",
                )
            ]
            for row in card.data["rows"]
        ],
    )


@router.get("/report/{slot_id}/{fmt}")
def report(slot_id: int, fmt: Literal["csv", "pdf"], user=exam_manager, db=database):
    t = slot_for(db, user, slot_id)
    rel = latest(db, t)
    if not rel or rel.state != "Published":
        raise HTTPException(409, "Publish first")
    entries = [c.data for c in cards(db, rel)]
    entries.sort(key=lambda e: e["sgpa"] or 0, reverse=True)
    rows = []
    rates = defaultdict(list)
    for entry in entries:
        failed = []
        for item in entry["rows"]:
            passed = item["grade"] not in ("F", "N", "Ab")
            rates[item["code"]].append(passed)
            if not passed:
                failed.append(item["code"])
        rates["Whole class"].append(not failed)
        rows.append(
            [
                "Topper"
                if entry["sgpa"] is not None and entry["sgpa"] == entries[0]["sgpa"]
                else "Student",
                item["usn"],
                item["name"],
                entry["sgpa"],
                ", ".join(failed),
            ]
        )
    rows = [
        ["Pass rate", key, "", f"{sum(v) / len(v):.2%}", ""] for key, v in rates.items()
    ] + rows
    headers = ["Measure", "USN / course", "Student", "SGPA / pass %", "Backlogs"]
    if fmt == "csv":
        return csv_response("results.csv", headers, rows)
    return pdf_report(
        "results.pdf",
        "Examination report",
        [rel.cohort, f"Version {rel.version}"],
        headers,
        rows,
    )


class Reason(BaseModel):
    reason: str = Field(min_length=3, max_length=500, pattern=r"\S")


@router.post("/request/{sid}")
def request_waiver(sid: int, body: Reason, p=student, db=database):
    serialize_writes(db, "schedule")
    if (
        not student_slots(db, p)
        .filter(
            TimetableSlot.subject_id == sid,
        )
        .first()
    ):
        raise HTTPException(403, "Unknown course")
    if next(academic_data(db, [p], [db.get(Subject, sid)]))["flag"] != "Warning":
        raise HTTPException(
            422, "Medical condonation requires attendance above 75% and below 85%"
        )
    if db.get(Condonation, (p.id, sid)):
        raise HTTPException(409, "Already requested")
    db.add(Condonation(student_id=p.id, subject_id=sid, reason=body.reason))
    db.commit()
    return {"message": "Request submitted"}


@router.post("/approve/{slot_id}/{student_id}")
def approve(slot_id: int, student_id: int, body: Reason, user=staff, db=database):
    if office(db, user) != "HOD":
        raise HTTPException(403, "HOD approval required")
    serialize_writes(db, "schedule")
    t = slot_for(db, user, slot_id)
    p = next((p for p in roster(db, t) if p.id == student_id), None)
    if not p:
        raise HTTPException(404, "Unknown student")
    entry = next(academic_data(db, [p], [db.get(Subject, t.subject_id)]))
    if entry["flag"] != "Warning":
        raise HTTPException(422, "Attendance outside condonation range")
    record = db.get(Condonation, (p.id, t.subject_id))
    if not record or record.approved_by:
        raise HTTPException(409, "A pending medical request is required")
    record.approved_by = user.id
    record.approved_at = datetime.utcnow()
    db.add(record)
    audit(
        db,
        user.id,
        "CONDONATION",
        "student",
        p.id,
        subject=t.subject_id,
        reason=body.reason,
    )
    db.commit()
    return {"message": "Condonation approved"}


def invite(db, account):
    enqueue(
        db,
        "welcome:" + str(account.id),
        account.email,
        "Activate your CampusERP access",
        f"Your campus ID is {account.username}. Open your college CampusERP login page and choose Forgot password. Enter this email and use the one-time code sent to you to set your password.",
    )


@router.post("/activate")
def activate(ids: list[int], user=admin, db=database):
    serialize_writes(db, "accounts")
    profiles = (
        db.query(NMAMCSEFacultyProfile)
        .filter(
            NMAMCSEFacultyProfile.directory_only,
            NMAMCSEFacultyProfile.faculty_id.in_(ids),
        )
        .all()
    )
    if not profiles or len(profiles) != len(set(ids)):
        raise HTTPException(422, "Select imported directory profiles")
    for profile in profiles:
        account = db.get(Faculty, profile.faculty_id).user
        if account.role != UserRole.FACULTY or account.is_active:
            raise HTTPException(409, "Faculty already active")
        account.is_active = True
        profile.directory_only = False
        invite(db, account)
        audit(db, user.id, "FACULTY_INVITE", "user", account.id)
    db.commit()
    return {"message": f"Activated {len(profiles)} faculty and queued invitations"}


@router.post("/import")
def import_students(file: UploadFile, user=admin, db=database):
    rows = read_table(
        file, ["usn", "full_name", "email", "branch", "semester", "section"]
    )
    serialize_writes(db, "accounts")
    errors = []
    for i, row in enumerate(rows, 2):
        try:
            usn = str(row.pop("usn") or "").strip()
            if (
                not usn
                or len(usn) > 40
                or any(
                    not str(v or "").strip() or len(str(v)) > 200 for v in row.values()
                )
            ):
                raise ValueError()
            req = RegisterRequest(enrollment_number=usn, **row)
            account = create_account(
                req,
                db,
                password_hash=get_password_hash(secrets.token_urlsafe(40)),
                commit=False,
                lock=False,
            )
            invite(db, account)
            audit(db, user.id, "IMPORT_STUDENT", "user", account.id)
        except (ValueError, ValidationError, KeyError, HTTPException) as exc:
            errors.append(
                f"Row {i}: "
                + str(
                    getattr(exc, "detail", "Check required columns, email and cohort")
                )
            )
    if errors:
        raise HTTPException(422, " · ".join(errors))
    db.commit()
    return {"message": f"Imported {len(rows)} students"}


@router.post("/promote/{slot_id}")
def promote(slot_id: int, user=admin, db=database):
    serialize_writes(db, "accounts")
    serialize_writes(db, "schedule")
    t = slot_for(db, user, slot_id)
    people = roster(db, t)
    release = latest(db, t)
    if release and release.state != "Published":
        raise HTTPException(409, "Complete the pending release before promotion.")
    if t.semester >= 8 or not people:
        raise HTTPException(409, "No eligible cohort")
    from app.models.services import TermChoice
    from app.models.all_models import Semester

    term = db.get(Subject, t.subject_id).semester
    year = int(term.academic_year[:4]) + (t.semester % 2 == 0)
    next_term = (
        db.query(Semester)
        .filter_by(semester_number=t.semester + 1, academic_year=f"{year}-{year + 1}")
        .first()
    )
    for p in people:
        db.merge(TermChoice(student_id=p.id, number=t.semester, term_id=term.id))
        if next_term:
            db.merge(
                TermChoice(student_id=p.id, number=t.semester + 1, term_id=next_term.id)
            )
        p.current_semester += 1
        audit(db, user.id, "PROMOTION", "student", p.id, semester=p.current_semester)
    db.commit()
    return {"message": f"Promoted {len(people)} students"}


@router.get("/notifications")
def notifications(user: User = Depends(get_current_user), db=database):
    q = db.query(Notification).filter_by(user_id=user.id)
    return dict(
        unread=q.filter_by(seen=False).count(),
        items=[
            dict(
                id=f"exam-{n.id}",
                title=n.content,
                content=n.content,
                posted_date=n.created,
                category="Academic",
            )
            for n in q.order_by(Notification.id.desc()).limit(50)
        ],
    )


@router.post("/read")
def read(user: User = Depends(get_current_user), db=database):
    db.query(Notification).filter_by(user_id=user.id).update({"seen": True})
    db.commit()
    return {"message": "Read"}


@router.get("/overview")
def overview(user: User = Depends(get_current_user), db=database):
    today = date.today()
    if user.role == UserRole.ADMIN:
        totals = (
            db.query(Attendance.date, Attendance.status, func.count())
            .group_by(Attendance.date, Attendance.status)
            .order_by(Attendance.date.desc())
            .limit(21)
        )
        trend = defaultdict(lambda: [0, 0])
        for day, status, count in totals:
            trend[str(day)][1] += count
            if status == AttendanceStatus.PRESENT:
                trend[str(day)][0] += count
        return dict(
            trend={
                day: round(100 * a / b, 1) for day, (a, b) in list(trend.items())[:7]
            },
            fees=db.query(func.sum(Fee.amount_paid)).scalar() or 0,
            pending=db.query(StudentApplication).filter_by(status="PENDING").count(),
            requests=[
                f"{p.enrollment_number} · {s.subject_code} · {p.section}"
                for c, p, s in db.query(Condonation, Student, Subject)
                .join(Student, Student.id == Condonation.student_id)
                .join(Subject, Subject.id == Condonation.subject_id)
                .filter(Condonation.approved_by == None)
            ],
        )
    if user.role == UserRole.STUDENT:
        p = user.student_profile
        slots = student_slots(db, p)
        rows = [r for r in published_work(db, p, p.current_semester, include_review=True)]
        return dict(
            rows=rows,
            today=[
                f"{t.start_time} · {t.subject_name} · {t.room_number}"
                for t in slots.filter_by(day_of_week=today.strftime("%A")).order_by(
                    TimetableSlot.start_time
                )
            ],
        )
    from app.api.routes.faculty_portal import get_faculty_dashboard

    low = []
    seen = set()
    for t in assigned_slots(db, user):
        if (t.subject_id, t.section) in seen:
            continue
        seen.add((t.subject_id, t.section))
        for row in academic_data(
            db, roster(db, t), [db.get(Subject, t.subject_id)], show_see=False
        ):
            if row["flag"] in ("Warning", "Critical"):
                low.append(
                    f"{row['usn']} · {row['code']} · {row['attendance']:.1f}% · {row['flag']}"
                )
    return dict(
        low=low,
        today=[
            f"{t['start']} · {t['subject']} · {t['section']} · "
            + ("Attendance pending" if t["pending"] else "Recorded")
            for t in get_faculty_dashboard(user, db)["today_classes"]
        ],
    )
