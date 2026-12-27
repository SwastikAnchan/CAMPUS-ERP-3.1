from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from typing import List
from app.db.database import get_db
from app.core.dependencies import get_current_student
from app.models.all_models import User, Student, Registration, Semester
from app.schemas.erp_schemas import RegistrationRecordResponse

from app.api.list_route import CollectionRoute

router = APIRouter(route_class=CollectionRoute)


@router.get("", response_model=List[RegistrationRecordResponse])
def get_registration_history(student: Student = Depends(get_current_student), db: Session = Depends(get_db)):
    regs = db.query(Registration, Semester).join(Semester, Semester.id == Registration.semester_id).filter(
        Registration.student_id == student.id).order_by(Registration.registration_date.desc(), Registration.id.desc())
    result = []
    for r, sem in regs:
        result.append(RegistrationRecordResponse(
            id=r.id,
            semester_number=sem.semester_number if sem else 0,
            academic_year=r.academic_year,
            registration_date=r.registration_date,
            status=r.status,
            registration_number=r.registration_number,
            remarks=r.remarks
        ))
    return result
