from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.routes.faculty_portal import assigned_slots, cohort_matches
from app.core.campus import student_slots, term_for
from app.core.dependencies import get_current_user, get_current_student
from app.db.database import get_db, serialize_writes
from app.models.academic import LectureGroup, LectureGroupMember
from app.models.all_models import Student, Subject, TimetableSlot
from app.schemas.erp_schemas import TimetableSlotResponse
from app.utils.enums import UserRole

router = APIRouter()
ELECTIVES = (
    ("CS2201-1", "CS2211-1"),
    ("CS3321-1", "CS2331-1"),
)


@router.get("", response_model=list[TimetableSlotResponse])
def get_timetable(current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    if current_user.role == UserRole.FACULTY:
        slots = assigned_slots(db, current_user)
    elif current_user.role == UserRole.STUDENT:
        if not current_user.student_profile:
            return []
        slots = student_slots(db, current_user.student_profile)
    else:
        slots = db.query(TimetableSlot)
    return slots.filter(TimetableSlot.period_number > 0).order_by(
        TimetableSlot.day_of_week, TimetableSlot.start_time, TimetableSlot.id
    ).all()



def official_sixth(db, student):
    """Only the signed-in student's 2026-27 section and verified groups."""
    from sqlalchemy import inspect, text
    import re

    if student.current_semester != 6 or db.get_bind().dialect.name != "mysql":
        return None
    section = re.sub(r"^SECTION\s+", "", student.section.strip().upper())
    branch = student.branch.lower().replace("&", "and").replace(" ", "")
    if section not in list("ABCDE") or branch not in {"cse", "computerscienceandengineering"}:
        return None
    term = term_for(db, student, 6)
    if not term or term.academic_year != "2026-2027":
        return None
    if not inspect(db.connection()).has_table("cse_vi_pdf_status_2627"):
        return None
    active = db.execute(text("SELECT active FROM cse_vi_pdf_status_2627 WHERE id=1")).scalar()
    if active is None:
        return None
    slots = student_slots(db, student)
    options = set()
    for code, batch in (slots.join(Subject, Subject.id == TimetableSlot.subject_id).join(LectureGroup, LectureGroup.slot_id == TimetableSlot.id)
                        .with_entities(Subject.subject_code, LectureGroup.batch)):
        key = (code or "").split("@")[0]
        if key in {"CS2201-1", "CS2211-1", "CS2222-1"}:
            options.add((key, batch))
    from app.models.academic import Lab, Member
    batches = set(db.query(Subject.subject_code, Lab.batch).join(
        TimetableSlot, TimetableSlot.subject_id == Subject.id
    ).join(Lab, Lab.slot == TimetableSlot.id).join(Member, Member.lab == Lab.id).filter(
        Member.student == student.id, TimetableSlot.id.in_(slots.with_entities(TimetableSlot.id).statement)
    ).all())
    batches = {(code.split("@")[0], batch) for code, batch in batches}
    rows = db.execute(text(
        "SELECT * FROM cse_vi_pdf_2627 WHERE sec IN (:sec,'ALL') ORDER BY rid"
    ), {"sec": section}).mappings().all()
    valid = options & {(r.code, r.batch) for r in rows if r.kind == "Elective"}
    if len(options) != 1:
        valid.clear()
    entries = []
    for r in rows:
        if active and r.kind != "Reserved":
            continue
        if r.kind == "Elective" and (r.code, r.batch) not in valid:
            continue
        if r.kind == "Lab":
            if r.sec == "ALL" and (r.code, r.batch) not in valid:
                continue
            if r.sec != "ALL" and (r.code, r.batch) not in batches:
                continue
        entries.append(dict(
            id=f"pdf-{r.rid}", semester=6, section=section, day_of_week=r.dy,
            start_time=r.tm, end_time=r.fin, period_number=r.p,
            subject_name=r.title, subject_code=r.code or "Reserved",
            faculty_name=" / ".join(x for x in [r.teacher, r.helper] if x) or "—",
            room_number=r.room or "—", lab=section + str(r.batch) if r.kind == "Lab" and r.sec != "ALL" else None,
        ))
    return {"available": False, "official": True, "active": bool(active), "entries": entries,
            "needs_choice": not valid, "needs_lab": not {"CS3602-1","CS2003-1"} <= {k for k,b in batches}}

def offered_electives(db, student):
    if student.current_semester != 6:
        return {}
    term = term_for(db, student, 6)
    if not term:
        return {}
    codes = {code for group in ELECTIVES for code in group}
    candidates = (
        db.query(TimetableSlot.id, Subject.subject_code, Subject.subject_name, LectureGroup.batch)
        .join(Subject, Subject.id == TimetableSlot.subject_id)
        .join(LectureGroup, LectureGroup.slot_id == TimetableSlot.id)
        .filter(
            cohort_matches(student.branch, 6, student.section), Subject.semester_id == term.id,
            TimetableSlot.period_number > 0,
        ).all()
    )
    offerings = {}
    for slot, stored_code, name, batch in candidates:
        code = stored_code.split("@", 1)[0]
        if code in codes:
            course = offerings.setdefault(code, {"name": name, "slots": [], "batches": {}})
            course["slots"].append(slot)
            course["batches"].setdefault(batch, []).append(slot)
    return offerings if set(offerings) == codes and all(
        len(option["batches"]) in (1, 3)
        and all(len(slots) == 3 for slots in option["batches"].values())
        for option in offerings.values()
    ) else {}


def selection(db, student, offerings, *, lock=False):
    slots = [slot for course in offerings.values() for slot in course["slots"]]
    query = db.query(LectureGroupMember.slot_id).filter(
        LectureGroupMember.student_id == student.id, LectureGroupMember.slot_id.in_(slots),
    )
    if lock:
        query = query.with_for_update()
    return {slot for (slot,) in query}


@router.get("/professional-electives")
def electives(student: Student = Depends(get_current_student), db: Session = Depends(get_db)):
    official = official_sixth(db, student)
    if official is not None:
        return official
    offerings = offered_electives(db, student)
    if not offerings:
        return {"available": False}
    chosen = selection(db, student, offerings)
    return {"available": True, "groups": [
        [{"code": code, "name": offerings[code]["name"], "chosen": bool(chosen.intersection(offerings[code]["slots"]))}
         for code in group] for group in ELECTIVES
    ]}


class ElectiveChoices(BaseModel):
    model_config = {"extra": "forbid"}
    group_1: Literal["CS2201-1", "CS2211-1"]
    group_2: Literal["CS3321-1", "CS2331-1"]


@router.post("/professional-electives")
def choose(body: ElectiveChoices, student: Student = Depends(get_current_student), db: Session = Depends(get_db)):
    serialize_writes(db, "schedule")
    if official_sixth(db, student) is not None:
        raise HTTPException(409, "Your department manages these elective groups.")
    offerings = offered_electives(db, student)
    if not offerings:
        raise HTTPException(409, "Elective selection is unavailable for this cohort.")
    existing = selection(db, student, offerings, lock=True)
    requested = (body.group_1, body.group_2)
    desired = set()
    for options, code in zip(ELECTIVES, requested, strict=True):
        if any(existing.intersection(offerings[other]["slots"]) for other in options if other != code):
            raise HTTPException(409, "An elective selection already exists. Contact campus administration.")
        batches = offerings[code]["batches"]
        chosen = [slots for slots in batches.values() if existing.intersection(slots)]
        if len(chosen) > 1:
            raise HTTPException(409, "Multiple batches are assigned. Contact campus administration.")
        if chosen:
            desired.update(chosen[0])
            continue
        counts = dict(
            db.query(LectureGroupMember.slot_id, func.count(LectureGroupMember.student_id))
            .filter(LectureGroupMember.slot_id.in_([min(slots) for slots in batches.values()]))
            .group_by(LectureGroupMember.slot_id).all()
        )
        batch = min(batches, key=lambda number: (counts.get(min(batches[number]), 0), number))
        desired.update(batches[batch])
    db.add_all(LectureGroupMember(slot_id=slot, student_id=student.id) for slot in desired - existing)
    db.commit()
    return {"saved": True}
