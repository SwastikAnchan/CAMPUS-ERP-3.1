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
