from fastapi import APIRouter, Depends

from app.core.dependencies import get_current_student
from app.models.all_models import Student
from app.schemas.erp_schemas import StudentProfileResponse

router = APIRouter()


@router.get("/me", response_model=StudentProfileResponse)
def get_my_student_profile(student: Student = Depends(get_current_student)):
    return student
