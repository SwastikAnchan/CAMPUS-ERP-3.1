from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_student
from app.db.database import get_db
from app.models.all_models import Mark, Semester, Student, Subject
from app.schemas.erp_schemas import SessionalMarksSummaryResponse, SubjectMarkResponse

router = APIRouter()


@router.get("", response_model=SessionalMarksSummaryResponse)
def get_marks(semester: int | None = Query(None, ge=1, le=12), student: Student = Depends(get_current_student),
              db: Session = Depends(get_db)):
    from app.models.exams import Score
    from app.core.exams import visible_internal_scores
    from app.core.campus import student_slots
    from app.models.all_models import TimetableSlot
    active = student_slots(db, student).with_entities(TimetableSlot.subject_id)
    data = db.query(Mark, Subject).join(Subject).join(Semester).join(Score, Score.legacy_id == Mark.id).filter(
        Mark.student_id == student.id, Score.student_id == student.id,
        Score.subject_id == Subject.id, visible_internal_scores(active.statement), Score.score == Mark.marks, Score.maximum == Mark.maximum_marks)
    if semester is not None:
        data = data.filter(Semester.semester_number == semester)
    obtained = maximum = 0.0
    results = []
    for mark, subject in data.order_by(Subject.subject_code, Mark.assessment_type):
        obtained += mark.marks
        maximum += mark.maximum_marks
        results.append(SubjectMarkResponse(subject_code=subject.subject_code, subject_name=subject.subject_name,
            assessment_type=mark.assessment_type, marks=mark.marks, maximum_marks=mark.maximum_marks,
            percentage=round(100 * mark.marks / mark.maximum_marks, 1)))
    return SessionalMarksSummaryResponse(marks_list=results, estimated_internal_total=obtained,
        max_internal_total=maximum, percentage=round(100 * obtained / maximum, 1) if maximum else 0)
