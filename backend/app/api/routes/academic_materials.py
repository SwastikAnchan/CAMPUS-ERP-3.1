from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.db.database import get_db
from app.models.all_models import AcademicMaterial, User
from app.schemas.erp_schemas import AcademicMaterialResponse
from app.utils.enums import MaterialType, UserRole

from app.api.list_route import CollectionRoute

router = APIRouter(route_class=CollectionRoute)
UPLOAD_DIR = Path("uploads").resolve()


def visible_materials(db: Session, user: User):
    query = db.query(AcademicMaterial)
    if user.role != UserRole.STUDENT:
        return query
    student = user.student_profile
    if not student:
        raise HTTPException(status_code=404, detail="Student profile not found.")
    return query.filter(
        AcademicMaterial.target_year.is_(None) | (AcademicMaterial.target_year == (student.current_semester + 1) // 2),
        AcademicMaterial.semester_number.is_(None) | (AcademicMaterial.semester_number == student.current_semester),
        AcademicMaterial.target_branch.is_(None) | AcademicMaterial.target_branch.in_(["", student.branch]),
        AcademicMaterial.target_section.is_(None) | AcademicMaterial.target_section.in_(["", student.section]),
    )


@router.get("", response_model=List[AcademicMaterialResponse])
def get_academic_materials(
    year: Optional[int] = Query(None, ge=1, le=6),
    branch: Optional[str] = None,
    section: Optional[str] = None,
    material_type: Optional[MaterialType] = None,
    search: Optional[str] = Query(None, max_length=150),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = visible_materials(db, current_user)
    if year is not None:
        query = query.filter(AcademicMaterial.target_year.is_(None) | (AcademicMaterial.target_year == year))
    if branch:
        query = query.filter(AcademicMaterial.target_branch.is_(None) | (AcademicMaterial.target_branch == branch))
    if section:
        query = query.filter(AcademicMaterial.target_section.is_(None) | AcademicMaterial.target_section.in_(["", section]))
    if material_type:
        query = query.filter(AcademicMaterial.material_type == material_type)
    if search:
        query = query.filter(
            AcademicMaterial.title.icontains(search, autoescape=True) |
            AcademicMaterial.subject_name.icontains(search, autoescape=True) |
            AcademicMaterial.subject_code.icontains(search, autoescape=True) |
            AcademicMaterial.description.icontains(search, autoescape=True)
        )
    return query.order_by(AcademicMaterial.upload_date.desc()).all()


@router.get("/{material_id}/download")
def download_material(material_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    material = visible_materials(db, current_user).filter(AcademicMaterial.id == material_id).first()
    if not material or not material.file_path or not material.file_path.startswith("/uploads/"):
        raise HTTPException(status_code=404, detail="Material file not found.")
    path = (UPLOAD_DIR / material.file_path.removeprefix("/uploads/")).resolve()
    if path.parent != UPLOAD_DIR or not path.is_file():
        raise HTTPException(status_code=404, detail="Material file not found.")
    return FileResponse(path, filename=path.name, media_type="application/octet-stream",
                        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"})
