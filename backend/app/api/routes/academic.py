from sqlalchemy import func
"""CIE sign-off, lab allocation and paired attendance hours."""

from datetime import date, datetime, timedelta, timezone
from typing import Literal
import hashlib, json, re
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, ConfigDict
from app.core.dependencies import get_current_user
from app.core.campus import office, student_slots
from app.core.audit import audit
from app.db.database import get_db, serialize_writes
from app.models.all_models import (
    Subject,
    Student,
    Semester,
    Faculty,
    TimetableSlot,
    Attendance,
    User,
)
from app.models.academic import Lab, Member, LabHour, Review, Room
from app.models.exams import Score
from app.utils.enums import AttendanceStatus, UserRole
from app.api.routes.exams import (
    slot_for,
    academic_data,
    roster,
    latest,
    exam_slots,
    classes,
    cohort_matches,
    config,
    rules,
)
from app.api.routes.faculty_portal import queue_attendance_email

router = APIRouter()
actor, database = Depends(get_current_user), Depends(get_db)


def guard(ok, msg="Permission denied", code=403):
    if not ok:
        raise HTTPException(code, msg)


def stage(db, t):
    row = db.get(Review, (t.subject_id, t.section))
    return dict(state=row.state, note=row.note) if row else dict(state="Draft", note="")


def fingerprint(db, t):
    s = db.get(Subject, t.subject_id)
    people = roster(db, t)
    rows = list(academic_data(db, people, [s], show_see=False))
    guard(
        rows and all(x["cie"] is not None for x in rows),
        "Complete all required CIE scores first",
        409,
    )
    data = [
        config(s, rules(db)),
        [
            (
                x["student_id"],
                x["cie"],
                [
                    (k, v["score"], v["maximum"], v["status"])
                    for k, v in sorted(x["scores"].items())
                ],
            )
            for x in rows
        ],
    ]
    return hashlib.sha256(
        json.dumps(data, sort_keys=True, default=str).encode()
    ).hexdigest()


def check_lock(db, t):
    rec = db.get(Review, (t.subject_id, t.section))
    guard(
        rec and rec.state == "Locked" and rec.fingerprint == fingerprint(db, t),
        "CIE approval and Examination Cell lock required for " + t.subject_code,
        409,
    )


def check_cohort(db, t):
    seen = set()
    for slot in db.query(TimetableSlot).filter(
        cohort_matches(t.branch, t.semester, t.section)
    ):
        if (
            slot.subject_id not in seen
            and db.get(Subject, slot.subject_id).semester_id
            == db.get(Subject, t.subject_id).semester_id
        ):
            check_lock(db, slot)
            seen.add(slot.subject_id)


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Action(Input):
    action: Literal["submit", "approve", "lock", "return"]
    note: str = Field(default="", max_length=400)


@router.post("/review/{slot}")
def review(slot: int, body: Action, u=actor, db=database):
    serialize_writes(db, "schedule")
    t = slot_for(db, u, slot)
    rel = latest(db, t)
    guard(
        not rel or rel.state == "Draft",
        "Return results to draft before editing CIE",
        409,
    )
    rec = db.get(Review, (t.subject_id, t.section)) or Review(
        subject=t.subject_id, section=t.section, state="Draft"
    )
    guard(
        office(db, u) != "HOD" or t.faculty.user_id != u.id,
        "Cannot review your own course",
    )
    role = office(db, u)
    transitions = {
        ("Draft", "submit", "FACULTY"): "Submitted",
        ("Submitted", "approve", "HOD"): "Approved",
        ("Approved", "lock", "EXAM_CELL"): "Locked",
        ("Submitted", "return", "HOD"): "Draft",
        ("Approved", "return", "EXAM_CELL"): "Draft",
        ("Locked", "return", "EXAM_CELL"): "Draft",
    }
    state = transitions.get((rec.state, body.action, role))
    guard(state, "Action unavailable for this role or review state")
    if state == "Approved":
        guard(
            rec.actor != u.id, "Another department head must review your own submission"
        )
    if state != "Draft":
        current = fingerprint(db, t)
        guard(
            state == "Submitted" or current == rec.fingerprint,
            "Scores or roster changed. Return for resubmission.",
            409,
        )
        rec.fingerprint = current
    else:
        guard(body.note, "Enter a reason for returning the sheet", 422)
    rec.actor, rec.state, rec.note = u.id, state, body.note
    db.add(rec)
    ids = [p.id for p in roster(db, t)]
    for row in db.query(Score).filter(
        Score.student_id.in_(ids), Score.subject_id == t.subject_id, Score.code != "SEE"
    ):
        row.published = state == "Locked"
        row.locked = state != "Draft"
    audit(
        db,
        u.id,
        "CIE_" + state.upper(),
        "timetable_slot",
        slot,
        note=body.note,
        portal=role,
    )
    db.commit()
    return {"message": "CIE · " + state}


def eligible(db, p):
    subjects = (
        db.query(Subject)
        .filter(
            Subject.id.in_(
                student_slots(db, p).with_entities(TimetableSlot.subject_id).statement
            ),
            Subject.course_type != "CIE_ONLY",
        )
        .all()
    )
    rows = list(academic_data(db, [p], subjects))
    guard(
        rows
        and all(
            x["flag"] == "OK" or x["flag"] == "Warning" and x["approved"] for x in rows
        ),
        "Attendance not cleared for all scheduled subjects",
        409,
    )


def natural(p):
    return [
        int(v) if v.isdigit() else v.lower()
        for v in re.split(r"(\d+)", p.enrollment_number)
    ]


def course(db, block):
    return db.get(TimetableSlot, block.slot)


def people(db, block):
    return (
        db.query(Student)
        .join(Member, Member.student == Student.id)
        .filter(Member.lab == block.id)
        .order_by(Student.enrollment_number)
        .all()
    )


def context(db, u):
    role = office(db, u)
    guard(role in ("ADMIN", "HOD", "FACULTY", "STUDENT"))
    q = db.query(Lab)
    if role == "STUDENT":
        q = q.join(Member, Member.lab == Lab.id).filter(
            Member.student == u.student_profile.id,
            Lab.slot.in_(
                student_slots(db, u.student_profile)
                .with_entities(TimetableSlot.id)
                .statement
            ),
        )
    elif role == "FACULTY":
        fid = u.faculty_profile.id
        q = q.filter((Lab.lead == fid) | (Lab.assistant == fid))
    elif role == "HOD":
        q = q.filter(
            Lab.slot.in_(exam_slots(db, u).with_entities(TimetableSlot.id).statement)
        )
    return q


@router.get("/labs")
def labs(u=actor, db=database):
    blocks = context(db, u).join(TimetableSlot, TimetableSlot.id == Lab.slot).add_entity(TimetableSlot).all()
    manager = office(db, u) in ("ADMIN", "HOD")
    staff_query = db.query(Faculty.id, Faculty.full_name).join(User).filter(User.role == UserRole.FACULTY)
    if not manager:
        staff_query = staff_query.filter(Faculty.id.in_({f for b, _ in blocks for f in (b.lead, b.assistant)}))
    staff = dict(staff_query.all())
    sizes = dict(
        db.query(Member.lab, func.count()).filter(Member.lab.in_([b.id for b, _ in blocks]))
        .group_by(Member.lab).all()
    ) if blocks else {}
    result = []
    for b, t in blocks:
        result.append(
            dict(
                id=b.id,
                slot=b.slot,
                room=b.room,
                day=b.day,
                start=b.start,
                end=b.end,
                period=b.period,
                batch=b.batch,
                section=t.section,
                semester=t.semester,
                subject=t.subject_name,
                code=t.subject_code,
                lead=b.lead,
                assistant=b.assistant,
                instructors=[staff.get(b.lead), staff.get(b.assistant)],
                size=sizes.get(b.id, 0),
            )
        )
    practical = (
        {
            s
            for (s,) in db.query(Subject.id).filter(
                Subject.course_type.in_(["IPCC_PBL", "LAB"])
            )
        }
        if manager
        else set()
    )
    return dict(
        blocks=result,
        rooms={r.name: r.capacity for r in db.query(Room)} if manager else {},
        staff=staff if manager else {},
        courses=[c for c in classes(u, db) if c["subject_id"] in practical]
        if manager
        else [],
    )


class Block(Input):
    slot: int
    room: str = Field(min_length=1, max_length=80)
    lead: int
    assistant: int
    batch: int = Field(ge=1, le=50)
    day: Literal[
        "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Auto"
    ]
    start: str = Field(pattern="^([01][0-9]|2[01]):[0-5][0-9]$")
    period: int = Field(ge=1, le=15)
    id: int | None = None


def overlaps(a, b, c, d):
    return a < d and b > c


def conflict(db, t, block, ids):
    year = db.get(Subject, t.subject_id).semester.academic_year
    instructors = {block.lead, block.assistant}
    # Period zero links a lab to its course. The real booking lives in Lab.
    lectures = (db.query(TimetableSlot).join(Subject, Subject.id == TimetableSlot.subject_id)
                .join(Semester, Semester.id == Subject.semester_id)
                .filter(Semester.academic_year == year,
                        TimetableSlot.day_of_week == block.day,
                        TimetableSlot.period_number > 0))
    for s in lectures:
        same = (s.branch, s.semester, s.section) == (t.branch, t.semester, t.section)
        when = f"{s.subject_code}, section {s.section}, {s.day_of_week} {s.start_time}–{s.end_time}"
        clash = overlaps(block.start, block.end, s.start_time, s.end_time)
        if same and (s.period_number in (block.period, block.period + 1) or clash):
            return f"Section already scheduled for {when}."
        if not clash:
            continue
        if s.faculty_id in instructors:
            role = "Lead" if s.faculty_id == block.lead else "Assistant"
            return f"{role} instructor already teaching {when}."
        if (s.room_number or "").casefold() == block.room.casefold():
            return f"Room {block.room} already booked for {when}."

    others = (db.query(Lab, TimetableSlot)
              .join(TimetableSlot, TimetableSlot.id == Lab.slot)
              .join(Subject, Subject.id == TimetableSlot.subject_id)
              .join(Semester, Semester.id == Subject.semester_id)
              .filter(Semester.academic_year == year, Lab.day == block.day, Lab.id != block.id))
    shared = {lid for (lid,) in db.query(Member.lab).filter(Member.student.in_(ids)).distinct()}
    for b, slot in others:
        when = f"{slot.subject_code}, batch {slot.section}{b.batch}, {b.day} {b.start}–{b.end}"
        clash = overlaps(block.start, block.end, b.start, b.end)
        if b.id in shared and (abs(b.period - block.period) < 2 or clash):
            return f"Students already scheduled for {when}."
        if not clash:
            continue
        if instructors & {b.lead, b.assistant}:
            role = "Lead" if block.lead in (b.lead, b.assistant) else "Assistant"
            return f"{role} instructor already assigned to {when}."
        if b.room.casefold() == block.room.casefold():
            return f"Room {block.room} already booked for {when}."
    return None


def check_theory(db, req):
    for b in db.query(Lab).filter_by(day=req.day):
        t = course(db, b)
        if db.get(Subject, t.subject_id).semester.academic_year != req.academic_year:
            continue
        same = (t.branch, t.section, t.semester) == (
            req.branch,
            req.section.upper(),
            req.semester,
        )
        clash = overlaps(
            b.start, b.end, req.start.strftime("%H:%M"), req.end.strftime("%H:%M")
        )
        guard(
            not (
                (same and req.period in (b.period, b.period + 1))
                or (
                    clash
                    and (
                        same
                        or req.faculty_id in (b.lead, b.assistant)
                        or req.room.casefold() == b.room.casefold()
                    )
                )
            ),
            "Conflicting laboratory block",
            409,
        )


@router.post("/labs")
def schedule(body: Block, u=actor, db=database):
    guard(office(db, u) in ("ADMIN", "HOD"))
    serialize_writes(db, "schedule")
    t = slot_for(db, u, body.slot)
    guard(body.id is None or body.id > 0, "Invalid session ID", 422)
    guard(
        db.get(Subject, t.subject_id).course_type in ("IPCC_PBL", "LAB"),
        "Select a practical or IPCC course. Configure the subject in Rules and imports first.",
        422,
    )
    guard(
        body.lead != body.assistant
        and db.query(Faculty)
        .join(User)
        .filter(
            User.role == UserRole.FACULTY, Faculty.id.in_([body.lead, body.assistant])
        )
        .count()
        == 2,
        "Choose two different instructors",
        422,
    )
    body.room = body.room.upper()
    space = db.get(Room, body.room)
    guard(space, "Administrator must register the lab first", 422)
    if body.id:
        b = context(db, u).filter(Lab.id == body.id).first()
        guard(b and b.slot == body.slot and b.batch == body.batch)
        guard(
            not db.query(LabHour).filter_by(lab=b.id).first(),
            "Recorded sessions cannot be rescheduled",
            409,
        )
    else:
        b = Lab()
    # Changing instructors must not repartition an imported or elective batch.
    saved_ids = [sid for (sid,) in db.query(Member.student).filter_by(lab=b.id)] if body.id else []
    if saved_ids:
        ids = saved_ids
    else:
        students = sorted(roster(db, t), key=natural)
        ids = [p.id for p in students[40 * (body.batch - 1) : 40 * body.batch]]
    fixed_time = body.id and (body.day, body.start, body.period) == (b.day, b.start, b.period)
    original_end = b.end if fixed_time else None
    guard(len(ids) <= space.capacity, "Batch exceeds room capacity", 409)
    guard(ids, "No students for this batch. Check semester registration.", 422)
    for peer in db.query(Lab).filter(Lab.slot == body.slot, Lab.id != body.id):
        existing = {m.student for m in db.query(Member).filter_by(lab=peer.id)}
        guard(
            (peer.batch != body.batch and not existing.intersection(ids))
            or (peer.batch == body.batch and existing == set(ids)),
            "Batch membership has changed. Review the roster before allocating.",
            409,
        )
    for k, v in body.model_dump(exclude={"id"}).items():
        setattr(b, k, v)
    options = (
        [(body.day, body.start, body.period)]
        if body.day != "Auto"
        else [
            (d, h, p)
            for d in [
                "Monday",
                "Tuesday",
                "Wednesday",
                "Thursday",
                "Friday",
                "Saturday",
            ]
            for h, p in [("09:00", 1), ("11:00", 3), ("14:00", 5)]
        ]
    )
    for b.day, b.start, b.period in options:
        b.end = original_end or (datetime.strptime(b.start, "%H:%M") + timedelta(hours=2)).strftime(
            "%H:%M"
        )
        reason = conflict(db, t, b, ids) if b.start < b.end else "Lab must end on the same day."
        if not reason:
            break
    else:
        raise HTTPException(409, reason if body.day != "Auto" else "No free block for this room, team and batch")
    db.add(b)
    db.flush()
    if not saved_ids:
        db.add_all([Member(lab=b.id, student=i) for i in ids])
    audit(db, u.id, "LAB_SCHEDULE", "lab", b.id)
    db.commit()
    return dict(
        message=f"{t.section}{b.batch} · {len(ids)} students · {b.day} {b.start}–{b.end}",
        id=b.id,
    )


class Roll(Input):
    day: date
    marks: dict[int, Literal["PRESENT", "ABSENT"]]


def assigned(db, u, lid, day):
    guard(office(db, u) == "FACULTY")
    b = context(db, u).filter(Lab.id == lid).first()
    guard(b)
    guard(
        day.strftime("%A") == b.day
        and day <= datetime.now(timezone(timedelta(hours=5, minutes=30))).date(),
        "Select a scheduled date up to today",
        422,
    )
    return b


@router.get("/labs/{lid}")
def roll(lid: int, day: date, u=actor, db=database):
    b = assigned(db, u, lid, day)
    records = {
        a.student_id: a.status
        for a in db.query(Attendance)
        .join(LabHour)
        .filter(LabHour.lab == lid, Attendance.date == day)
    }
    return [
        dict(
            id=p.id, name=p.full_name, usn=p.enrollment_number, status=records.get(p.id)
        )
        for p in people(db, b)
    ]


@router.post("/labs/{lid}")
def mark(lid: int, body: Roll, u=actor, db=database):
    serialize_writes(db, "schedule")
    b = assigned(db, u, lid, body.day)
    t = course(db, b)
    group = people(db, b)
    guard(
        set(body.marks) == {p.id for p in group} and group,
        "Submit the entire batch",
        422,
    )
    guard(
        set(body.marks) <= {p.id for p in roster(db, t)},
        "Cohort changed. Review batch membership.",
        409,
    )
    for p in group:
        for period in [b.period, b.period + 1]:
            a = (
                db.query(Attendance)
                .filter_by(student_id=p.id, date=body.day, class_number=period)
                .first()
            )
            if a:
                link = db.get(LabHour, a.id)
                guard(
                    link and link.lab == lid,
                    "Period already recorded for another class",
                    409,
                )
                if a.status.value == body.marks[p.id]:
                    continue
                guard(a.edit_count < 2, "Edit limit reached", 409)
                a.edit_count += 1
            else:
                a = Attendance(
                    student_id=p.id,
                    subject_id=t.subject_id,
                    date=body.day,
                    class_number=period,
                )
                db.add(a)
            a.status = AttendanceStatus(body.marks[p.id])
            db.flush()
            if not db.get(LabHour, a.id):
                db.add(LabHour(lab=lid, attendance=a.id))
            if period == b.period:
                queue_attendance_email(
                    db,
                    a,
                    p,
                    db.get(Subject, t.subject_id),
                    u.faculty_profile.full_name,
                    None,
                )
    audit(db, u.id, "LAB_ATTENDANCE", "lab", lid, day=str(body.day))
    db.commit()
    return dict(message="Two attendance hours saved per student")


portals = APIRouter()


@portals.get("/{workspace}/summary")
def summary(workspace: str, u=actor, db=database):
    from app.models.services import Office, Request, SessionRecord
    from app.api.routes.services import reviewers
    from sqlalchemy import func
    from collections import Counter

    role = office(db, u)
    guard(workspace == role.lower())
    department = None
    if role == "SUPER_ADMIN":
        chart = {
            k.value.title(): n
            for k, n in db.query(User.role, func.count()).group_by(User.role)
        }
        metrics = {
            "Accounts": sum(chart.values()),
            "Office grants": db.query(Office).count(),
            "Active sessions": db.query(SessionRecord)
            .filter(
                SessionRecord.revoked == False,
                SessionRecord.expires > datetime.utcnow(),
            )
            .count(),
        }
    elif role in ("HOD", "EXAM_CELL", "FACULTY", "ADMIN"):
        if role == "HOD":
            department = db.get(Office, u.id).department
        keys = {(t.subject_id, t.section) for t in exam_slots(db, u)}
        states = {(r.subject, r.section): r.state for r in db.query(Review)}
        counts = Counter(states.get(k, "Draft") for k in keys)
        chart = {k: counts[k] for k in ["Draft", "Submitted", "Approved", "Locked"]}
        metrics = {
            "Course sections": len(keys),
            "Awaiting review": counts[
                "Approved" if role == "EXAM_CELL" else "Submitted"
            ],
            "Pending requests": db.query(Request)
            .filter(reviewers(db, u), Request.state == "Pending", Request.owner != u.id)
            .count(),
        }
    else:
        chart = {"Classes": student_slots(db, u.student_profile).count()}
        metrics = chart

    def pairs(d):
        return [dict(label=k, value=v) for k, v in d.items()]

    return dict(metrics=pairs(metrics), chart=pairs(chart), department=department)


class LabRoom(Input):
    name: str = Field(min_length=1, max_length=80)
    capacity: int = Field(ge=1, le=500)


@router.post("/rooms")
def room(body: LabRoom, u=actor, db=database):
    guard(office(db, u) == "ADMIN")
    serialize_writes(db, "schedule")
    key = body.name.upper()
    guard(len(key) <= 80, "Name too long", 422)
    for b in db.query(Lab).filter_by(room=key):
        guard(
            db.query(Member).filter_by(lab=b.id).count() <= body.capacity,
            "A scheduled group exceeds the new capacity",
            409,
        )
    db.merge(Room(name=key, capacity=body.capacity))
    audit(db, u.id, "LAB_ROOM", "user", u.id, room=key, capacity=body.capacity)
    db.commit()
    return dict(message="Laboratory saved")
