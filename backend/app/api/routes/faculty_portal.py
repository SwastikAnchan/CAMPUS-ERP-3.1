from fastapi import APIRouter, Depends, HTTPException, Query, File, UploadFile, Form
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import date, datetime,timedelta,timezone
from io import BytesIO
from pypdf import PdfReader
from pypdf.errors import PdfReadError
import uuid
from app.db.database import get_db
from app.core.audit import audit
from app.core.campus import in_term, lecture_visible
from app.core.email_delivery import queue_attendance_email
from app.core.dependencies import require_role
from app.models.all_models import User, Student, Subject, Attendance, Mark, AcademicMaterial, TimetableSlot
from app.utils.enums import UserRole, AttendanceStatus, AssessmentType, MaterialType
from pydantic import BaseModel, Field, HttpUrl, model_validator
from sqlalchemy import and_, case, func, or_
from app.api.routes.academic_materials import UPLOAD_DIR

from app.api.list_route import CollectionRoute

router = APIRouter(route_class=CollectionRoute)

MAX_PDF_BYTES = 10 * 1024 * 1024
staff_user = require_role([UserRole.FACULTY, UserRole.ADMIN])


class MarkAttendanceItem(BaseModel):
    student_id: int = Field(gt=0)
    subject_id: int = Field(gt=0)
    date: date
    status: AttendanceStatus
    class_number: int = Field(default=1, ge=1, le=16)
    class_numbers: Optional[List[int]] = Field(default=None, max_length=16)


class SubmitMarkItem(BaseModel):
    student_id: int = Field(gt=0)
    subject_id: int = Field(gt=0)
    assessment_type: AssessmentType
    marks: float = Field(ge=0, allow_inf_nan=False)
    maximum_marks: float = Field(default=30.0, gt=0, le=1000, allow_inf_nan=False)
    lock: bool = False

    @model_validator(mode="after")
    def validate_marks(self):
        if self.marks > self.maximum_marks:
            raise ValueError("Marks cannot exceed the maximum.")
        return self


class UploadMaterialRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: Optional[str] = Field(default=None, max_length=8000)
    subject_code: str = Field(min_length=1, max_length=100)
    subject_name: str = Field(min_length=1, max_length=200)
    external_link: Optional[HttpUrl] = None
    material_type: MaterialType = MaterialType.NOTE
    target_year: Optional[int] = None
    semester_number: Optional[int] = None
    target_branch: Optional[str] = None
    target_section: Optional[str] = None
    due_date: Optional[date] = None


def assigned_slots(db: Session, user: User):
    query = db.query(TimetableSlot)
    if user.role == UserRole.ADMIN:
        return query
    faculty = user.faculty_profile
    if not faculty:
        return query.filter(TimetableSlot.id == -1)
    return query.filter(TimetableSlot.faculty_id == faculty.id)


def cohort_text(value):
    value = func.replace(value, "\u00a0", " ")
    value = func.replace(value, "\t", " ")
    value = func.replace(value, "\u200b", "")
    return func.lower(func.trim(value))


def branch_key(value):
    name = func.replace(func.replace(cohort_text(value), "&", "and"), " ", "")
    return case((name == "computerscienceandengineering", "cse"), else_=name)


def section_key(value):
    name = cohort_text(value)
    return case(
        (name.startswith("section "), func.trim(func.substr(name, 9))),
        else_=name,
    )


def cohort_matches(branch, semester, section):
    requested_section = section_key(section)
    assigned_section = section_key(TimetableSlot.section)
    return and_(
        TimetableSlot.semester == semester,
        branch_key(TimetableSlot.branch) == branch_key(branch),
        or_(
            assigned_section == requested_section,
            and_(TimetableSlot.semester == 6, branch_key(TimetableSlot.branch) == "cse",
                 assigned_section == "all", requested_section.in_(("a", "b", "c", "d", "e"))),
        ),
    )


def student_section_for_slot(slot):
    if (slot.semester == 6 and slot.section.strip().lower() == "all"
            and slot.branch.lower().replace("&", "and").replace(" ", "")
            in ("cse", "computerscienceandengineering")):
        return section_key(Student.section).in_(("a", "b", "c", "d", "e"))
    return section_key(Student.section) == section_key(slot.section)


def assigned_students(db: Session, user: User):
    students = db.query(Student).join(User).filter(User.is_active.is_(True))
    if user.role == UserRole.ADMIN:
        return students
    from sqlalchemy import select
    from app.models.all_models import Semester
    from app.models.services import TermChoice
    # Correlate the outer student with the assigned teaching year.
    selected = select(TermChoice.term_id).where(TermChoice.student_id==Student.id,
        TermChoice.number==Student.current_semester).correlate(Student).scalar_subquery()
    return students.filter(assigned_slots(db,user).join(Subject,Subject.id==TimetableSlot.subject_id).filter(
        cohort_matches(Student.branch, Student.current_semester, Student.section),
        lecture_visible(TimetableSlot.id, Student.id),
        or_(selected==None,Subject.semester_id==selected)
    ).correlate(Student).exists())


def validate_class_record(db: Session, user: User, student_id: int, subject_id: int):
    if db.bind.dialect.name == "sqlite":
        # Serialize writers before reading existing records.
        from sqlalchemy import text
        connection = db.connection()
        if not connection.connection.driver_connection.in_transaction:
            connection.execute(text("BEGIN IMMEDIATE"))
    student = db.query(Student).filter_by(id=student_id).with_for_update().first()
    subject = db.get(Subject, subject_id)
    if not student or not subject:
        raise HTTPException(status_code=404, detail="Student or subject not found.")
    if not db.query(Student.id).filter(Student.id == student.id, in_term(subject.semester_id,student.current_semester)).first():
        raise HTTPException(409,"Check this student's academic term registration.")
    assignments = assigned_slots(db, user).filter(
        cohort_matches(student.branch, student.current_semester, student.section),
        TimetableSlot.subject_id == subject.id,
    )
    if user.role == UserRole.FACULTY:
        assignments = assignments.filter(lecture_visible(TimetableSlot.id, student.id))
    if not assignments.first():
        raise HTTPException(status_code=403, detail="This subject is outside your assigned student cohort.")
    return student, subject, assignments


@router.get("/dashboard")
def get_faculty_dashboard(current_user: User = Depends(staff_user), db: Session = Depends(get_db)):
    faculty = current_user.faculty_profile
    subject_codes = assigned_slots(db, current_user).with_entities(TimetableSlot.subject_id)
    subjects = db.query(Subject).filter(Subject.id.in_(subject_codes.statement)).order_by(Subject.subject_code).all()
    display_name = faculty.full_name if faculty else current_user.username
    today = datetime.now(timezone(timedelta(hours=5,minutes=30))).date()
    todays_classes = assigned_slots(db, current_user).filter_by(day_of_week=today.strftime("%A")).all()
    from app.api.routes.exams import roster
    marked = {}
    for subject_id, period, sid in db.query(Attendance.subject_id, Attendance.class_number, Attendance.student_id).filter(
            Attendance.date == today, Attendance.subject_id.in_({s.subject_id for s in todays_classes})):
        marked.setdefault((subject_id,period),set()).add(sid)
    rosters = {}
    for slot in todays_classes:
        key = (slot.subject_id,slot.section)
        if key not in rosters:
            rosters[key] = {s.id for s in roster(db,slot)}
    return {
        "faculty_name": display_name,
        "employee_id": faculty.employee_id if faculty else current_user.username,
        "department": faculty.department if faculty else "Administration",
        "designation": faculty.designation if faculty else "Administrator",
        "assigned_subjects": [{"id": s.id, "code": s.subject_code, "name": s.subject_name, "credits": s.credits} for s in subjects],
        "total_students": assigned_students(db, current_user).count(),
        "today_classes": [
            {"subject": slot.subject_name, "room": slot.room_number, "start": slot.start_time, "end": slot.end_time,
             "section": slot.section, "period": slot.period_number,
             "subject_id":slot.subject_id, "semester":slot.semester, "branch":slot.branch,
             "pending": bool(rosters[slot.subject_id,slot.section] - marked.get((slot.subject_id,slot.period_number),set())),
             "size":len(rosters[slot.subject_id,slot.section]),
             "marked":len(rosters[slot.subject_id,slot.section] & marked.get((slot.subject_id,slot.period_number),set()))}
            for slot in sorted(todays_classes, key=lambda item: item.start_time)
        ],
        "total_materials_uploaded": db.query(AcademicMaterial).filter_by(uploaded_by_name=display_name).count(),
    }


@router.get("/classes")
def get_faculty_classes(current_user: User = Depends(staff_user), db: Session = Depends(get_db)):
    from app.models.all_models import Semester
    slots = (assigned_slots(db, current_user)
             .join(Subject, Subject.id == TimetableSlot.subject_id)
             .join(Semester, Semester.id == Subject.semester_id)
             .add_entity(Subject).add_columns(Semester.academic_year)
             .order_by(Semester.academic_year.desc(), TimetableSlot.semester,
                       TimetableSlot.section, Subject.subject_code, TimetableSlot.id))
    classes = {}
    for slot, subject, academic_year in slots:
        key = (slot.semester, slot.branch, slot.section, subject.id)
        classes[key] = {
            "academic_year":academic_year, "semester": slot.semester, "year": (slot.semester + 1) // 2, "branch": slot.branch,
            "section": slot.section, "subject_code": subject.subject_code, "subject_name": subject.subject_name,
            "subject_id": subject.id, "room_number": slot.room_number, "faculty_name": slot.faculty_name,
        }
    return list(classes.values())


@router.get("/students")
def get_enrolled_students(subject_id: int | None = None, branch: Optional[str] = None, semester: Optional[int] = None,
                          section: Optional[str] = None, current_user: User = Depends(staff_user),
                          db: Session = Depends(get_db)):
    query = assigned_students(db, current_user)
    if subject_id:
        slots = assigned_slots(db, current_user).filter_by(subject_id=subject_id)
        if slots.with_entities(TimetableSlot.id).first() is None:
            raise HTTPException(403, "Outside your assignments")
        subject = db.get(Subject, subject_id)
        query = query.filter(in_term(subject.semester_id, subject.semester.semester_number))
        if current_user.role == UserRole.FACULTY:
            teaching = slots.filter(
                cohort_matches(Student.branch, Student.current_semester, Student.section),
                lecture_visible(TimetableSlot.id, Student.id),
            )
            query = query.filter(teaching.correlate(Student).exists())
    if branch:
        query = query.filter(branch_key(Student.branch) == branch_key(branch))
    if semester is not None:
        query = query.filter(Student.current_semester == semester)
    if section:
        if section.strip().lower() == "all" and semester == 6 and subject_id:
            query = query.filter(section_key(Student.section).in_(("a", "b", "c", "d", "e")))
        else:
            query = query.filter(section_key(Student.section) == section_key(section))
    return [
        {"id": s.id, "enrollment_number": s.enrollment_number, "college_id": s.college_id,
         "full_name": s.full_name, "branch": s.branch, "semester": s.current_semester,
         "section": s.section, "cgpa": s.cgpa, "backlogs": s.backlogs}
        for s in query.order_by(Student.enrollment_number)
    ]


@router.post("/attendance")
def mark_attendance(items: List[MarkAttendanceItem], current_user: User = Depends(staff_user), db: Session = Depends(get_db)):
    from app.db.database import serialize_writes
    serialize_writes(db,"schedule")
    added_count = 0
    if not items or len(items) > 500:
        raise HTTPException(status_code=422, detail="Submit between 1 and 500 attendance records.")
    from app.core.exams import rules
    policy = rules(db)
    authorizations = {}
    schedules = {}
    seen = set()
    for item in sorted(items, key=lambda record: record.student_id):
        key = item.student_id, item.subject_id
        if key not in authorizations:
            authorizations[key] = validate_class_record(db, current_user, *key)
        student, subject, assignments = authorizations[key]
        if item.date > datetime.now(timezone(timedelta(hours=5,minutes=30))).date():
            raise HTTPException(status_code=422, detail="Attendance cannot be recorded for a future date.")
        # Determine slots to mark (single period or multi-period combined class e.g. [2, 3])
        slots = item.class_numbers if (item.class_numbers and len(item.class_numbers) > 0) else [item.class_number]
        
        for slot in dict.fromkeys(slots):
            entry_key = (item.student_id, item.date, slot)
            if entry_key in seen:
                raise HTTPException(422, "Duplicate student and period in this save.")
            seen.add(entry_key)
            if not 1 <= slot <= 16:
                raise HTTPException(status_code=422, detail="Period must be between 1 and 16.")
            existing = db.query(Attendance).filter(
                Attendance.student_id == item.student_id,
                Attendance.subject_id == item.subject_id,
                Attendance.date == item.date,
                Attendance.class_number == slot
            ).first()

            from app.models.academic import LabHour, Lab, Member
            if (existing and db.get(LabHour,existing.id)) or db.query(Lab).join(Member).filter(Member.student==item.student_id,Lab.day==item.date.strftime("%A"),Lab.period.in_([slot,slot-1]),Lab.slot.in_(db.query(TimetableSlot.id).join(Subject).filter(Subject.semester_id==subject.semester_id).statement)).first():
                raise HTTPException(409,"Record this two-hour session through Labs")
            previous = existing.status if existing else None
            if existing and previous == item.status:
                continue
            if existing:
                if (existing.edit_count or 0) >= 2 and current_user.role != UserRole.ADMIN:
                    raise HTTPException(409, "Attendance has already been edited twice. Ask an administrator to correct it.")
                existing.status = item.status
                existing.edit_count = (existing.edit_count or 0) + 1
                record = existing
            else:
                record = Attendance(student_id=item.student_id, subject_id=item.subject_id, date=item.date,
                                    status=item.status, class_number=slot, edit_count=0)
                db.add(record)
            db.flush()
            faculty = current_user.faculty_profile
            schedule_key = (subject.id, student.branch, student.section, item.date, slot)
            if schedule_key not in schedules:
                schedules[schedule_key] = assignments.filter_by(period_number=slot, day_of_week=item.date.strftime("%A")).first()
            schedule = schedules[schedule_key]
            queue_attendance_email(db, record, student, subject,
                                   faculty.full_name if faculty else current_user.username, schedule)
            audit(db, current_user.id, "ATTENDANCE_SAVE", "attendance", record.id,
                  before=previous.value if previous else None, after=item.status.value)
            if policy.alert_email and record.status == AttendanceStatus.ABSENT:
                counts = db.query(Attendance.status).filter_by(student_id=student.id, subject_id=subject.id).all()
                rate = 100 * sum(status == AttendanceStatus.PRESENT for status, in counts) / len(counts)
                if rate < policy.attendance:
                    from app.core.email_delivery import enqueue
                    level = "Critical" if rate <= policy.attendance - policy.condone else "Warning"
                    enqueue(db, f"low:{student.id}:{subject.id}:{level}:{item.date}", student.email,
                            f"{level} · {subject.subject_code}", f"Attendance {rate:.2f}% · required {policy.attendance}%")
            added_count += 1

    db.commit()
    return {"message": f"Successfully recorded attendance for {added_count} period records."}


def save_marks(items: List[SubmitMarkItem], user: User, db: Session):
    if not items or len(items) > 500:
        raise HTTPException(status_code=422, detail="Submit between 1 and 500 mark records.")
    from app.db.database import serialize_writes
    from app.api.routes.exams import latest
    serialize_writes(db,"schedule")
    for item in sorted(items, key=lambda record: record.student_id):
        _, _, assignments = validate_class_record(db, user, item.student_id, item.subject_id)
        from app.api.routes.academic import stage
        if stage(db,assignments.first())['state']!='Draft':raise HTTPException(409,"CIE submitted")
        release=latest(db,assignments.first())
        if release and release.state!="Draft":
            raise HTTPException(409,"Return this cohort to draft before editing marks.")
        fields = {"student_id": item.student_id, "subject_id": item.subject_id,
                  "assessment_type": item.assessment_type}
        record = db.query(Mark).filter_by(**fields).first()
        from app.core.exams import migrate_mark
        from app.models.exams import Score
        code = item.assessment_type.value
        if db.query(Score).filter_by(student_id=item.student_id,subject_id=item.subject_id,code=code).first():
            raise HTTPException(409, "Use the CIE editor for this migrated record.")
        previous = record.marks if record else None
        if record and record.is_locked:
            if record.marks == item.marks and record.maximum_marks == item.maximum_marks:
                continue
            raise HTTPException(409, "This assessment is locked. Ask an administrator to unlock it.")
        if not record:
            record = Mark(**fields)
            db.add(record)
        record.marks = item.marks
        record.maximum_marks = item.maximum_marks
        record.is_locked = item.lock
        record.updated_by = user.id
        record.updated_at = datetime.utcnow()
        db.flush()
        migrate_mark(db, record)
        audit(db, user.id, "MARK_SAVE", "mark", record.id, before=previous, after=item.marks, locked=item.lock)
    db.commit()


@router.post("/marks")
def submit_sessional_marks(item: SubmitMarkItem, current_user: User = Depends(staff_user),
                          db: Session = Depends(get_db)):
    save_marks([item], current_user, db)
    return {"message": "Sessional marks recorded successfully."}


@router.post("/marks/bulk")
def submit_bulk_sessional_marks(items: List[SubmitMarkItem], current_user: User = Depends(staff_user),
                               db: Session = Depends(get_db)):
    save_marks(items, current_user, db)
    return {"message": f"Successfully updated {len(items)} mark records."}



@router.get("/records")
def class_records(subject_id: int, branch: str, semester: int, section: str,
                  class_date: date | None = None, assessment: AssessmentType | None = None,
                  user: User = Depends(staff_user), db: Session = Depends(get_db)):
    if (class_date is None) == (assessment is None):
        raise HTTPException(422, "Choose a class date or an assessment.")
    slot = assigned_slots(db, user).filter(
        cohort_matches(branch, semester, section), TimetableSlot.subject_id == subject_id,
    ).first()
    if not slot:
        raise HTTPException(403, "The class is outside your assignments.")
    students = assigned_students(db, user).filter(
        in_term(db.get(Subject,subject_id).semester_id,slot.semester),
        branch_key(Student.branch) == branch_key(slot.branch),
        Student.current_semester == slot.semester,
        student_section_for_slot(slot),
    )
    if user.role == UserRole.FACULTY:
        students = students.filter(lecture_visible(slot.id, Student.id))
    students = students.with_entities(Student.id)
    if class_date is not None:
        rows = db.query(Attendance).filter(Attendance.student_id.in_(students.statement),
                                          Attendance.subject_id == subject_id, Attendance.date == class_date)
        return [{"student_id": row.student_id, "period": row.class_number, "status": row.status} for row in rows]
    rows = db.query(Mark).filter(Mark.student_id.in_(students.statement), Mark.subject_id == subject_id,
                                 Mark.assessment_type == assessment)
    return [{"id": row.id, "student_id": row.student_id, "marks": row.marks,
             "maximum_marks": row.maximum_marks, "is_locked": row.is_locked} for row in rows]


@router.patch("/marks/{mark_id}/unlock")
def unlock_mark(mark_id: int, admin: User = Depends(require_role([UserRole.ADMIN])), db: Session = Depends(get_db)):
    mark = db.query(Mark).filter_by(id=mark_id).with_for_update().first()
    if not mark:
        raise HTTPException(404, "Assessment record not found.")
    from app.models.exams import Score
    db.query(Score).filter_by(legacy_id=mark.id).update({"locked": False})
    mark.is_locked = False
    audit(db, admin.id, "MARK_UNLOCK", "mark", mark.id)
    db.commit()
    return {"message": "Assessment unlocked."}


def material_scope(db, user, req):
    query = assigned_slots(db, user).filter_by(subject_code=req.subject_code)
    if req.target_branch:
        query = query.filter_by(branch=req.target_branch)
    if req.target_section:
        query = query.filter_by(section=req.target_section)
    if req.semester_number:
        query = query.filter_by(semester=req.semester_number)
    if req.target_year:
        query = query.filter(TimetableSlot.semester.in_([req.target_year * 2 - 1, req.target_year * 2]))
    slots = query.all()
    cohorts = {(slot.branch, slot.semester, slot.section) for slot in slots}
    if not cohorts:
        raise HTTPException(status_code=403, detail="Select a subject and cohort from your teaching assignments.")
    if user.role == UserRole.FACULTY:
        if len(cohorts) != 1:
            raise HTTPException(status_code=422, detail="Choose a specific branch, semester, and section for this material.")
        req.target_branch, req.semester_number, req.target_section = cohorts.pop()
        req.target_year = (req.semester_number + 1) // 2


def store_material(req, db, user, filename=None):
    material_scope(db, user, req)
    if req.external_link and len(str(req.external_link)) > 255:
        raise HTTPException(422, "Use a resource link of at most 255 characters.")
    if not req.title.strip() or not (filename or req.external_link):
        raise HTTPException(status_code=422, detail="Add a title and a PDF or web link.")
    subject = db.query(Subject).filter_by(subject_code=req.subject_code).first()
    if not subject:
        raise HTTPException(status_code=404, detail="Subject not found.")
    faculty = user.faculty_profile
    material = AcademicMaterial(
        title=req.title.strip(), description=req.description, subject_code=subject.subject_code,
        subject_name=subject.subject_name, uploaded_by_name=faculty.full_name if faculty else user.username,
        file_path=f"/uploads/{filename}" if filename else None,
        external_link=str(req.external_link) if req.external_link else None, material_type=req.material_type,
        target_year=req.target_year, semester_number=req.semester_number, target_branch=req.target_branch,
        target_section=req.target_section, due_date=req.due_date,
    )
    db.add(material)
    db.flush()
    return material


@router.post("/materials")
def upload_study_material(req: UploadMaterialRequest, current_user: User = Depends(staff_user), db: Session = Depends(get_db)):
    material = store_material(req, db, current_user)
    db.commit()
    return {"id": material.id, "message": "Academic material published."}


@router.post("/materials/upload-file")
def upload_material_file(
    title: str = Form(..., min_length=1, max_length=200),
    subject_code: str = Form(..., min_length=1, max_length=100),
    subject_name: str = Form(..., min_length=1, max_length=200),
    material_type: MaterialType = Form(MaterialType.NOTE),
    description: Optional[str] = Form(None, max_length=8000),
    target_year: Optional[int] = Form(None),
    semester_number: Optional[int] = Form(None),
    target_branch: Optional[str] = Form(None),
    target_section: Optional[str] = Form(None),
    external_link: Optional[HttpUrl] = Form(None),
    due_date: Optional[date] = Form(None),
    file: Optional[UploadFile] = File(None),
    current_user: User = Depends(staff_user),
    db: Session = Depends(get_db)
):
    req = UploadMaterialRequest(
        title=title, subject_code=subject_code, subject_name=subject_name, material_type=material_type,
        description=description, target_year=target_year, semester_number=semester_number,
        target_branch=target_branch, target_section=target_section, external_link=external_link, due_date=due_date,
    )
    filename = None
    content = None
    if file and file.filename:
        content = file.file.read(MAX_PDF_BYTES + 1)
        if len(content) > MAX_PDF_BYTES:
            raise HTTPException(status_code=413, detail="PDF files must be 10 MB or smaller.")
        if not file.filename.lower().endswith(".pdf") or not content.startswith(b"%PDF-"):
            raise HTTPException(status_code=415, detail="Upload a PDF file.")
        try:
            pdf = PdfReader(BytesIO(content), strict=True)
            if pdf.is_encrypted:
                raise ValueError("encrypted PDF")
            root = pdf.root_object
            names = root.get("/Names")
            names = names.get_object() if names else {}
            if "/JavaScript" in names or "/EmbeddedFiles" in names or "/OpenAction" in root or "/AA" in root:
                raise ValueError("active PDF")
            if not 1 <= len(pdf.pages) <= 500:
                raise ValueError("page count")
        except (PdfReadError, ValueError, KeyError, TypeError, RecursionError):
            raise HTTPException(415, "Upload a readable PDF with 1–500 pages and no encryption or active attachments.")
        filename = f"{uuid.uuid4().hex}.pdf"

    material = store_material(req, db, current_user, filename)
    path = UPLOAD_DIR / filename if filename else None
    try:
        if path:
            UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as output:
                output.write(content)
        db.commit()
    except Exception:
        db.rollback()
        if path:
            path.unlink(missing_ok=True)
        raise
    return {"message": "Academic material published.", "id": material.id, "title": material.title}
