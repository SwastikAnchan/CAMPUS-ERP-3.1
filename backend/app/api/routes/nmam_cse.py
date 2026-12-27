from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import case
from sqlalchemy.orm import Session

from app.core.dependencies import require_role
from app.db.database import get_db
from app.models.nmam_cse import NMAMCSECurriculumEntry, NMAMCSEFacultyProfile
from app.utils.enums import UserRole

from app.api.list_route import CollectionRoute

router = APIRouter(route_class=CollectionRoute, dependencies=[Depends(require_role([UserRole.ADMIN]))])


@router.get("")
def catalog(db: Session = Depends(get_db)):
    courses = db.query(NMAMCSECurriculumEntry).order_by(
        case((NMAMCSECurriculumEntry.semester.is_(None), 1), else_=0),
        NMAMCSECurriculumEntry.semester, NMAMCSECurriculumEntry.entry_id,
    )
    faculty = db.query(NMAMCSEFacultyProfile).order_by(NMAMCSEFacultyProfile.name)
    return {
        "courses": [dict(row.details, id=row.entry_id, subject_id=row.subject_id) for row in courses],
        "faculty": [{"id": row.site_id, "name": row.name, "email": row.email, "designation": row.designation,
                     "joining_date": row.details.get("joining_date"),
                     "faculty_id": row.faculty_id} for row in faculty],
    }


@router.get("/faculty/{site_id}")
def profile(site_id: str, db: Session = Depends(get_db)):
    row = db.get(NMAMCSEFacultyProfile, site_id)
    if row is None:
        raise HTTPException(404, "Faculty profile not found.")
    return row.details
