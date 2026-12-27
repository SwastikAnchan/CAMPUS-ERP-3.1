from app.api.routes.academic_materials import visible_materials
from datetime import date
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import case, func
from sqlalchemy.orm import Session
from app.db.database import get_db
from app.core.dependencies import get_current_user, get_current_student
from app.models.all_models import (
    User, Student, Attendance, Fee, PlacementDrive, Message, AcademicMaterial, Notice
)
from app.schemas.erp_schemas import DashboardSummaryResponse, StudentProfileResponse, NoticeResponse
from app.utils.enums import AttendanceStatus, MaterialType, UserRole

router = APIRouter()


@router.get("", response_model=DashboardSummaryResponse)
def get_dashboard_data(current_user: User = Depends(get_current_user), student: Student = Depends(get_current_student), db: Session = Depends(get_db)):
    from app.api.routes.exams import transcript
    published = transcript(db,student.id)
    # Calculate overall attendance dynamically from DB
    from app.core.campus import term_for
    from app.api.routes.attendance import get_attendance_summary
    term = term_for(db, student, student.current_semester)
    summary = get_attendance_summary(student.current_semester, student, db)
    total_classes = summary['total_classes']
    present_classes = summary['present_classes']
    overall_perc = round((present_classes / total_classes * 100), 1) if total_classes > 0 else 0.0

    # Dynamic Fee Status
    remaining = Fee.total_fee - Fee.amount_paid
    current_term = Fee.semester_id == (term.id if term else -1)
    count, total_fee_due, previous_due = db.query(
        func.count(case((current_term, Fee.id))),
        func.coalesce(func.sum(case((current_term, remaining), else_=0)), 0),
        func.coalesce(func.sum(case((current_term, 0), else_=remaining)), 0),
    ).filter(Fee.student_id == student.id).one()
    fee_stat = "UNASSIGNED" if not count else ("PAID" if total_fee_due <= 0 else "PENDING")

    # Dynamic Notices from DB
    notices = db.query(Notice).order_by(Notice.posted_date.desc()).limit(5).all()

    # Dynamic Placements count
    placements_count = db.query(PlacementDrive).filter(PlacementDrive.drive_date >= date.today()).count()

    # Dynamic Unread messages count
    messages_count = db.query(Message).filter(Message.receiver_id == current_user.id, Message.is_read == False).count()

    # Dynamic Pending assignments count
    assignments_count = visible_materials(db, current_user).filter(AcademicMaterial.material_type == MaterialType.ASSIGNMENT).count()

    return {
        "student": StudentProfileResponse(
            id=student.id,
            user_id=student.user_id,
            enrollment_number=student.enrollment_number,
            college_id=student.college_id or f"NMAM{student.admission_year % 100}{student.id:04d}",
            full_name=student.full_name,
            email=student.email,
            phone=student.phone,
            branch=student.branch,
            current_semester=student.current_semester,
            admission_year=student.admission_year,
            section=student.section,
            date_of_birth=student.date_of_birth,
            cgpa=published["cgpa"] if published["cgpa"] is not None else student.cgpa,
            backlogs=len(published["backlogs"]) if published["cards"] else student.backlogs,
            skills=student.skills,
            resume_link=student.resume_link,
            github_link=student.github_link,
            linkedin_link=student.linkedin_link,
            preferred_roles=student.preferred_roles
        ),
        "overall_attendance_percentage": overall_perc,
        "total_classes": total_classes,
        "present_classes": present_classes,
        "fee_status": fee_stat, "previous_due": previous_due,
        "fee_due_amount": total_fee_due,
        "recent_notices": [
            NoticeResponse(
                id=n.id,
                title=n.title,
                content=n.content,
                category=n.category or "ACADEMIC",
                posted_by=n.posted_by,
                posted_date=n.posted_date
            ) for n in notices
        ],
        "upcoming_placements_count": placements_count,
        "unread_messages_count": messages_count,
        "pending_assignments_count": assignments_count,
    }

