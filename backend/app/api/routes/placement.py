from datetime import date
from typing import Literal
from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError
from app.utils.enums import UserRole
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from app.db.database import get_db
from app.core.dependencies import get_current_user, get_current_student, require_role
from app.models.all_models import User, Student, PlacementDrive, PlacementApplication
from app.schemas.erp_schemas import PlacementDriveResponse, PlacementProfileUpdateRequest, StudentProfileResponse

from app.api.list_route import CollectionRoute

router = APIRouter(route_class=CollectionRoute)


@router.get("", response_model=List[PlacementDriveResponse])
def get_placement_drives(current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    return db.query(PlacementDrive).order_by(PlacementDrive.drive_date.asc()).all()


@router.patch("/profile", response_model=StudentProfileResponse)
def update_placement_profile(
    req: PlacementProfileUpdateRequest,
    student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    student.skills = req.skills
    if req.resume_link is not None:
        student.resume_link = req.resume_link
    if req.github_link is not None:
        student.github_link = req.github_link
    if req.linkedin_link is not None:
        student.linkedin_link = req.linkedin_link
    if req.preferred_roles is not None:
        student.preferred_roles = req.preferred_roles

    db.commit()
    db.refresh(student)
    return student


@router.get("/applications")
def my_placement_applications(student: Student = Depends(get_current_student), db: Session = Depends(get_db)):
    applications = db.query(PlacementApplication).filter_by(student_id=student.id).all()
    return [{"drive_id": entry.drive_id, "status": entry.status} for entry in applications]


@router.post("/{drive_id}/apply", status_code=201)
def apply_for_drive(drive_id: int, student: Student = Depends(get_current_student), db: Session = Depends(get_db)):
    drive = db.query(PlacementDrive).filter_by(id=drive_id).with_for_update().first()
    if not drive:
        raise HTTPException(status_code=404, detail="Placement drive not found.")
    if drive.application_deadline < date.today() or drive.drive_date < date.today():
        raise HTTPException(status_code=409, detail="Applications for this drive are closed.")
    db.add(PlacementApplication(drive_id=drive.id, student_id=student.id))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="You already applied for this drive.")
    return {"drive_id": drive.id, "status": "SUBMITTED"}


@router.get("/{drive_id}/applications")
def list_drive_applications(drive_id: int, current_user: User = Depends(require_role([UserRole.ADMIN])),
                            db: Session = Depends(get_db)):
    results = db.query(PlacementApplication, Student).join(Student).filter(PlacementApplication.drive_id == drive_id)
    return [{"id": entry.id, "name": student.full_name, "campus_id": student.enrollment_number,
             "status": entry.status} for entry, student in results.order_by(PlacementApplication.applied_at)]


class ApplicationReview(BaseModel):
    status: Literal["SUBMITTED", "SHORTLISTED", "REJECTED", "SELECTED"]


@router.patch("/applications/{application_id}")
def review_placement_application(application_id: int, review: ApplicationReview,
                                 current_user: User = Depends(require_role([UserRole.ADMIN])),
                                 db: Session = Depends(get_db)):
    application = db.get(PlacementApplication, application_id)
    if not application:
        raise HTTPException(status_code=404, detail="Application not found.")
    application.status = review.status
    db.commit()
    return {"message": "Application status updated."}
