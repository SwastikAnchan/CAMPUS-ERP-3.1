from typing import Annotated
from pydantic import StringConstraints
from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import date, datetime
from app.utils.enums import (
    UserRole, AttendanceStatus, NocStatus, AssessmentType,
    FeeStatus, GrievanceStatus, MaterialType,
)


# Student & Dashboard Schemas
class StudentProfileResponse(BaseModel):
    id: int
    user_id: int
    enrollment_number: str
    college_id: Optional[str] = None
    full_name: str
    email: str
    phone: Optional[str] = None
    branch: str
    current_semester: int
    admission_year: int
    section: str
    date_of_birth: Optional[date] = None
    cgpa: float = 0.0
    backlogs: int = 0
    skills: Optional[str] = None
    resume_link: Optional[str] = None
    github_link: Optional[str] = None
    linkedin_link: Optional[str] = None
    preferred_roles: Optional[str] = None

    class Config:
        from_attributes = True



class NoticeResponse(BaseModel):
    id: int
    title: str
    content: str
    category: str
    posted_by: str
    posted_date: date

    class Config:
        from_attributes = True


class DashboardSummaryResponse(BaseModel):
    student: StudentProfileResponse
    overall_attendance_percentage: float
    total_classes: int
    present_classes: int
    previous_due: float = 0
    fee_status: str
    fee_due_amount: float
    recent_notices: List[NoticeResponse]
    upcoming_placements_count: int
    unread_messages_count: int
    pending_assignments_count: int


# Attendance Schemas
class SubjectAttendanceSummary(BaseModel):
    has_lab: bool = False
    lab_periods: int = 0
    lab_present: int = 0
    lab_absent: int = 0
    subject_id: int
    subject_code: str
    subject_name: str
    credits: int
    total_classes: int
    present_classes: int
    absent_classes: int
    percentage: float
    lecture_start: Optional[date] = None
    lecture_updated: Optional[date] = None


class AttendanceSummaryResponse(BaseModel):
    standard: int
    critical: int
    overall_percentage: float
    total_classes: int
    present_classes: int
    absent_classes: int
    last_reset_event: Optional[str] = None
    subjects: List[SubjectAttendanceSummary]


class DayWiseAttendanceRecord(BaseModel):
    is_lab: bool = False
    lab_batch: Optional[int] = None
    id: int
    date: date
    subject_code: str
    subject_name: str
    status: AttendanceStatus
    class_number: int

    class Config:
        from_attributes = True


class AttendanceCalculatorRequest(BaseModel):
    present_classes: int=Field(ge=0)
    total_classes: int=Field(ge=0)
    remaining_classes: int=Field(ge=0)
    required_percentage: float=Field(default=85,gt=0,lt=100)


class AttendanceCalculatorResponse(BaseModel):
    current_percentage: float
    max_possible_percentage: float
    required_additional_classes: int
    is_possible: bool
    message: str


# Registration Log Schema
class RegistrationRecordResponse(BaseModel):
    id: int
    semester_number: int
    academic_year: str
    registration_date: date
    status: str
    registration_number: str
    remarks: Optional[str]


# NOC Application Schemas
class NocCreateRequest(BaseModel):
    application_type: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=3000)]


class NocResponse(BaseModel):
    id: int
    student_id: int
    application_type: str
    reason: str
    status: NocStatus
    applied_at: datetime
    reviewed_at: Optional[datetime]
    remarks: Optional[str]

    class Config:
        from_attributes = True


# Fee Info Schemas
class FeeResponse(BaseModel):
    id: int
    semester_number: int
    academic_year: str
    total_fee: float
    amount_paid: float
    remaining_due: float
    payment_date: Optional[date]
    payment_status: FeeStatus
    receipt_number: Optional[str]


# Sessional Marks Schemas
class SubjectMarkResponse(BaseModel):
    subject_code: str
    subject_name: str
    assessment_type: AssessmentType
    marks: float
    maximum_marks: float
    percentage: float


class SessionalMarksSummaryResponse(BaseModel):
    percentage: float = 0
    marks_list: List[SubjectMarkResponse]
    estimated_internal_total: float
    max_internal_total: float


# Messaging & Grievance Schemas
class MessageCreateRequest(BaseModel):
    receiver_username: str
    subject: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
    content: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=8000)]
    is_grievance: bool = False


class MessageResponse(BaseModel):
    id: int
    sender_id: int
    sender_name: str
    receiver_id: Optional[int]
    subject: str
    content: str
    is_read: bool
    is_grievance: bool
    grievance_status: Optional[GrievanceStatus]
    created_at: datetime


# Placement Schemas
class PlacementProfileUpdateRequest(BaseModel):
    skills: str
    resume_link: Optional[str] = None
    github_link: Optional[str] = None
    linkedin_link: Optional[str] = None
    preferred_roles: Optional[str] = None


class PlacementDriveResponse(BaseModel):
    id: int
    company_name: str
    job_role: str
    eligibility_criteria: str
    drive_date: date
    application_deadline: date
    salary_package: str
    preparation_resources: Optional[str]

    class Config:
        from_attributes = True


# Forum Schemas
class ForumPostCreateRequest(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    content: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=8000)]


class ForumCommentResponse(BaseModel):
    id: int
    author_name: str
    content: str
    created_at: datetime


class ForumPostResponse(BaseModel):
    id: int
    title: str
    content: str
    author_name: str
    created_at: datetime
    comments: List[ForumCommentResponse] = []


# Timetable Schema
class TimetableSlotResponse(BaseModel):
    subject_id: int
    id: int
    semester: int
    branch: str
    section: str
    period_number: int = 1
    subject_code: Optional[str] = None
    subject_name: str
    faculty_name: str
    day_of_week: str
    start_time: str
    end_time: str
    room_number: str

    class Config:
        from_attributes = True


# Academic Materials Schema
class AcademicMaterialResponse(BaseModel):
    id: int
    title: str
    description: Optional[str] = None
    subject_code: str
    subject_name: str
    uploaded_by_name: str
    file_path: Optional[str] = None
    external_link: Optional[str] = None
    material_type: MaterialType
    target_year: Optional[int] = None
    semester_number: Optional[int] = None
    target_branch: Optional[str] = None
    target_section: Optional[str] = None
    due_date: Optional[date] = None
    upload_date: date

    class Config:
        from_attributes = True


