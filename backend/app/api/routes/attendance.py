import math
from app.models.academic import LabHour, Member, Lab
from app.models.all_models import TimetableSlot
from app.core.campus import term_for
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from app.db.database import get_db
from app.core.dependencies import get_current_student
from app.models.all_models import User, Student, Attendance, Subject, Semester, AttendanceResetEvent
from app.schemas.erp_schemas import (
    AttendanceSummaryResponse, SubjectAttendanceSummary,
    DayWiseAttendanceRecord, AttendanceCalculatorRequest, AttendanceCalculatorResponse
)
from app.utils.enums import AttendanceStatus

router = APIRouter()


@router.get("/semesters")
def get_student_semesters(student: Student = Depends(get_current_student), db: Session = Depends(get_db)):
    semesters = db.query(Semester).order_by(Semester.semester_number.asc(), Semester.academic_year.desc()).all()
    results = []
    available = set()
    data = db.query(Attendance, Subject.semester_id).join(Subject).filter(Attendance.student_id == student.id)
    by_term = {}
    for entry, term_id in data:
        by_term.setdefault(term_id, []).append(entry)

    selected = {n: term_for(db, student, n) for n in {s.semester_number for s in semesters}}
    for sem in semesters:
        if selected[sem.semester_number] != sem:
            continue
        if sem.semester_number in available:
            continue
        available.add(sem.semester_number)
        atts = by_term.get(sem.id, [])

        t = len(atts)
        p = sum(1 for a in atts if a.status == AttendanceStatus.PRESENT)
        ab = sum(1 for a in atts if a.status == AttendanceStatus.ABSENT)
        perc = round((p / t * 100), 1) if t > 0 else 0.0

        results.append({
            "semester_number": sem.semester_number,
            "academic_year": sem.academic_year,
            "is_current": (sem.semester_number == student.current_semester),
            "overall_percentage": perc,
            "total_classes": t,
            "present_classes": p,
            "absent_classes": ab
        })

    if not any(semester["is_current"] for semester in results):
        results.append({
            "semester_number": student.current_semester,
            "academic_year": None,
            "is_current": True,
            "overall_percentage": 0.0,
            "total_classes": 0,
            "present_classes": 0,
            "absent_classes": 0,
        })
        results.sort(key=lambda semester: semester["semester_number"])

    return results


@router.get("/summary", response_model=AttendanceSummaryResponse)
def get_attendance_summary(semester: int = None, student: Student = Depends(get_current_student), db: Session = Depends(get_db)):
    from app.core.exams import rules
    policy = rules(db)
    # Determine targeted semester
    target_sem_num = semester if semester else student.current_semester
    target_sem = term_for(db, student, target_sem_num)

    # An unscheduled semester has no subjects or attendance.
    subjects = []
    if target_sem:
        subjects = db.query(Subject).filter(
            Subject.semester_id == target_sem.id,
            Subject.branch == student.branch
        ).all()
        if not subjects:
            subjects = db.query(Subject).filter(Subject.semester_id == target_sem.id).all()

    sub_ids = [s.id for s in subjects]

    # Query latest reset event (only applicable for current semester)
    latest_reset = None
    if semester is None or semester == student.current_semester:
        latest_reset = db.query(AttendanceResetEvent).order_by(AttendanceResetEvent.created_at.desc()).first()

    query = db.query(Attendance).filter(Attendance.student_id == student.id, Attendance.subject_id.in_(sub_ids)) if sub_ids else db.query(Attendance).filter(Attendance.id == -1)
    if latest_reset:
        query = query.filter(Attendance.date >= latest_reset.effective_date)

    records = query.outerjoin(LabHour, LabHour.attendance == Attendance.id).add_columns(LabHour.lab).all()
    attendances = [a for a, _ in records]
    lab_ids = {a.id for a, lab in records if lab is not None}
    assigned = {sid for (sid,) in db.query(TimetableSlot.subject_id)
                .join(Lab, Lab.slot == TimetableSlot.id).join(Member, Member.lab == Lab.id)
                .filter(Member.student == student.id, TimetableSlot.subject_id.in_(sub_ids))}
    total_classes = len(attendances)
    present_classes = sum(1 for a in attendances if a.status == AttendanceStatus.PRESENT)
    absent_classes = sum(1 for a in attendances if a.status == AttendanceStatus.ABSENT)
    overall_perc = round((present_classes / total_classes * 100), 1) if total_classes > 0 else 0.0

    # Group by subject
    subject_summaries = []
    grouped = {}
    for entry in attendances:
        grouped.setdefault(entry.subject_id, []).append(entry)
    for sub in subjects:
        sub_att = grouped.get(sub.id, [])
        s_total = len(sub_att)
        s_present = sum(1 for a in sub_att if a.status == AttendanceStatus.PRESENT)
        s_absent = sum(1 for a in sub_att if a.status == AttendanceStatus.ABSENT)
        s_perc = round((s_present / s_total * 100), 1) if s_total > 0 else 0.0

        dates = [a.date for a in sub_att]
        l_start = min(dates) if dates else None
        l_updated = max(dates) if dates else None

        labs = [a for a in sub_att if a.id in lab_ids or sub.course_type == "LAB"]
        subject_summaries.append(SubjectAttendanceSummary(
            has_lab=bool(labs) or sub.id in assigned or sub.course_type in ("LAB", "IPCC_PBL"),
            lab_periods=len(labs),
            lab_present=sum(a.status == AttendanceStatus.PRESENT for a in labs),
            lab_absent=sum(a.status == AttendanceStatus.ABSENT for a in labs),
            subject_id=sub.id,
            subject_code=sub.subject_code,
            subject_name=sub.subject_name,
            credits=sub.credits,
            total_classes=s_total,
            present_classes=s_present,
            absent_classes=s_absent,
            percentage=s_perc,
            lecture_start=l_start,
            lecture_updated=l_updated
        ))

    reset_info = f"{latest_reset.reset_type} (Effective {latest_reset.effective_date})" if latest_reset else None

    return {
        "standard": policy.attendance,
        "critical": policy.attendance - policy.condone,
        "overall_percentage": overall_perc,
        "total_classes": total_classes,
        "present_classes": present_classes,
        "absent_classes": absent_classes,
        "last_reset_event": reset_info,
        "subjects": subject_summaries
    }


@router.get("/day-wise", response_model=List[DayWiseAttendanceRecord])
def get_day_wise_attendance(semester: int = None, student: Student = Depends(get_current_student), db: Session = Depends(get_db)):
    target_sem_num = semester if semester else student.current_semester
    target_sem = term_for(db, student, target_sem_num)

    if target_sem is None:
        return []

    subjects = db.query(Subject).filter(
        Subject.semester_id == target_sem.id,
        Subject.branch == student.branch,
    ).all()
    if not subjects:
        subjects = db.query(Subject).filter(Subject.semester_id == target_sem.id).all()
    query = db.query(Attendance).filter(
        Attendance.student_id == student.id,
        Attendance.subject_id.in_([subject.id for subject in subjects]),
    )

    if target_sem_num == student.current_semester:
        reset = db.query(AttendanceResetEvent).order_by(AttendanceResetEvent.created_at.desc()).first()
        if reset:
            query = query.filter(Attendance.date >= reset.effective_date)
    records = (query.join(Subject, Subject.id == Attendance.subject_id)
               .outerjoin(LabHour, LabHour.attendance == Attendance.id)
               .outerjoin(Lab, Lab.id == LabHour.lab)
               .add_entity(Subject).add_columns(Lab.batch)
               .order_by(Attendance.date.desc(), Attendance.class_number).all())
    
    result = []
    for r, sub, batch in records:
        result.append(DayWiseAttendanceRecord(
            id=r.id, is_lab=batch is not None or sub.course_type == "LAB", lab_batch=batch,
            date=r.date,
            subject_code=sub.subject_code if sub else "N/A",
            subject_name=sub.subject_name if sub else "N/A",
            status=r.status,
            class_number=r.class_number
        ))
    return result


@router.post("/calculate", response_model=AttendanceCalculatorResponse)
def calculate_attendance(req: AttendanceCalculatorRequest, student: Student = Depends(get_current_student)):
    P = req.present_classes
    T = req.total_classes
    if P>T:raise HTTPException(422,"Present hours exceed conducted hours")
    R = req.remaining_classes


    if T <= 0:
        return AttendanceCalculatorResponse(
            current_percentage=0.0,
            max_possible_percentage=100.0 if R > 0 else 0.0,
            required_additional_classes=0,
            is_possible=True,
            message="No classes conducted yet."
        )

    current_perc = round((P / T) * 100, 2)
    max_possible_perc = round(((P + R) / (T + R)) * 100, 2)

    # Check if student already meets requirement
    if P*100 >= req.required_percentage*T+int(req.required_percentage==75):
        return AttendanceCalculatorResponse(
            current_percentage=current_perc,
            max_possible_percentage=max_possible_perc,
            required_additional_classes=0,
            is_possible=True,
            message=f"You already meet or exceed the required {req.required_percentage}% attendance!"
        )

    # Calculate additional required classes: x = ceil((target * T - P) / (1 - target))
    x = math.ceil((req.required_percentage*T-100*P+int(req.required_percentage==75))/(100-req.required_percentage))

    if x <= R:
        return AttendanceCalculatorResponse(
            current_percentage=current_perc,
            max_possible_percentage=max_possible_perc,
            required_additional_classes=x,
            is_possible=True,
            message=f"You need to attend at least {x} out of the remaining {R} classes to reach {req.required_percentage}%."
        )
    else:
        return AttendanceCalculatorResponse(
            current_percentage=current_perc,
            max_possible_percentage=max_possible_perc,
            required_additional_classes=x,
            is_possible=False,
            message=f"It is mathematically impossible to reach {req.required_percentage}% even if you attend all {R} remaining classes. Maximum possible attendance is {max_possible_perc}%."
        )
