from datetime import datetime, date
from sqlalchemy import Column, Integer, String, Boolean, Float, DateTime, Date, ForeignKey, Enum as SQLEnum, Text, UniqueConstraint, CheckConstraint, Index, Numeric, JSON, LargeBinary
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.mysql import MEDIUMBLOB
from app.db.database import Base
from app.utils.enums import (
    UserRole, AttendanceStatus, NocStatus, AssessmentType,
    FeeStatus, GrievanceStatus, MaterialType,
)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(255), unique=True, index=True, nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    phone = Column(String(255), nullable=True, index=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(SQLEnum(UserRole), default=UserRole.STUDENT, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    failed_logins = Column(Integer, default=0, nullable=False)
    locked_until = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)

    student_profile = relationship("Student", back_populates="user", uselist=False)
    faculty_profile = relationship("Faculty", back_populates="user", uselist=False)


class Student(Base):
    __tablename__ = "students"
    __table_args__ = (Index("ix_students_cohort", "branch", "current_semester", "section"),)

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
    enrollment_number = Column(String(255), unique=True, index=True, nullable=False)
    college_id = Column(String(255), unique=True, index=True, nullable=True)
    full_name = Column(String(255), nullable=False)
    email = Column(String(255), nullable=False)
    phone = Column(String(255), nullable=True)
    branch = Column(String(255), nullable=False)
    current_semester = Column(Integer, nullable=False)
    admission_year = Column(Integer, nullable=False)
    section = Column(String(255), nullable=False)
    date_of_birth = Column(Date, nullable=True)
    gender = Column(String(30))
    address = Column(Text)
    guardian_name = Column(String(160))
    guardian_phone = Column(String(24))
    guardian_email = Column(String(254))
    blood_group = Column(String(5))
    admission_type = Column(String(32))
    previous_qualification = Column(String(160))
    photo = Column(LargeBinary().with_variant(MEDIUMBLOB(), "mysql"))
    cgpa = Column(Float, default=0.0)
    backlogs = Column(Integer, default=0)
    skills = Column(Text, nullable=True)
    resume_link = Column(String(255), nullable=True)
    github_link = Column(String(255), nullable=True)
    linkedin_link = Column(String(255), nullable=True)
    preferred_roles = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="student_profile")
    enrollments = relationship("Enrollment", back_populates="student")
    attendances = relationship("Attendance", back_populates="student")
    registrations = relationship("Registration", back_populates="student")
    noc_applications = relationship("NocApplication", back_populates="student")
    fees = relationship("Fee", back_populates="student")
    marks = relationship("Mark", back_populates="student")


class Faculty(Base):
    __tablename__ = "faculty"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
    employee_id = Column(String(255), unique=True, index=True, nullable=False)
    full_name = Column(String(255), nullable=False)
    department = Column(String(255), nullable=False)
    designation = Column(String(255), nullable=False)
    email = Column(String(255), nullable=False)
    phone = Column(String(255), nullable=True)

    user = relationship("User", back_populates="faculty_profile")


class Semester(Base):
    __tablename__ = "semesters"
    __table_args__ = (UniqueConstraint("semester_number", "academic_year", name="uq_semester_year"),)

    id = Column(Integer, primary_key=True, index=True)
    semester_number = Column(Integer, nullable=False)
    academic_year = Column(String(255), nullable=False)
    start_date = Column(Date, nullable=True)
    end_date = Column(Date, nullable=True)
    is_current = Column(Boolean, default=False)

    subjects = relationship("Subject", back_populates="semester")


class Subject(Base):
    __tablename__ = "subjects"

    id = Column(Integer, primary_key=True, index=True)
    subject_code = Column(String(255), unique=True, index=True, nullable=False)
    subject_name = Column(String(255), nullable=False)
    semester_id = Column(Integer, ForeignKey("semesters.id"), nullable=False)
    branch = Column(String(255), nullable=False)
    credits = Column(Integer, default=3)
    course_type = Column(String(20), default="THEORY", nullable=False)
    formula = Column(JSON(none_as_null=True))

    semester = relationship("Semester", back_populates="subjects")
    enrollments = relationship("Enrollment", back_populates="subject")
    attendances = relationship("Attendance", back_populates="subject")
    marks = relationship("Mark", back_populates="subject")


class Enrollment(Base):
    __tablename__ = "enrollments"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False)
    subject_id = Column(Integer, ForeignKey("subjects.id"), nullable=False)
    semester_id = Column(Integer, ForeignKey("semesters.id"), nullable=False)

    student = relationship("Student", back_populates="enrollments")
    subject = relationship("Subject", back_populates="enrollments")


class Attendance(Base):
    __tablename__ = "attendance"
    __table_args__ = (UniqueConstraint("student_id", "subject_id", "date", "class_number", name="uq_attendance_period"),
                      CheckConstraint("class_number BETWEEN 1 AND 16", name="ck_attendance_period"),)

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False)
    subject_id = Column(Integer, ForeignKey("subjects.id"), nullable=False)
    date = Column(Date, nullable=False)
    status = Column(SQLEnum(AttendanceStatus), default=AttendanceStatus.PRESENT, nullable=False)
    class_number = Column(Integer, default=1, nullable=False)
    edit_count = Column(Integer, default=0)

    student = relationship("Student", back_populates="attendances")
    subject = relationship("Subject", back_populates="attendances")


class AttendanceResetEvent(Base):
    __tablename__ = "attendance_reset_events"

    id = Column(Integer, primary_key=True, index=True)
    reset_type = Column(String(255), nullable=False)  # e.g., 'SESSIONAL_1', 'SESSIONAL_2', 'SEMESTER'
    effective_date = Column(Date, nullable=False)
    remarks = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class Registration(Base):
    __tablename__ = "registrations"
    __table_args__ = (UniqueConstraint("student_id", "semester_id", name="uq_registration_term"),)

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False)
    semester_id = Column(Integer, ForeignKey("semesters.id"), nullable=False)
    academic_year = Column(String(255), nullable=False)
    registration_date = Column(Date, default=date.today)
    status = Column(String(255), default="APPROVED")
    registration_number = Column(String(255), unique=True, nullable=False)
    remarks = Column(String(255), nullable=True)

    student = relationship("Student", back_populates="registrations")


class NocApplication(Base):
    __tablename__ = "noc_applications"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False)
    application_type = Column(String(255), nullable=False)
    reason = Column(Text, nullable=False)
    status = Column(SQLEnum(NocStatus), default=NocStatus.PENDING, nullable=False)
    applied_at = Column(DateTime, default=datetime.utcnow)
    reviewed_at = Column(DateTime, nullable=True)
    reviewer_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    remarks = Column(Text, nullable=True)

    student = relationship("Student", back_populates="noc_applications")


class Fee(Base):
    __tablename__ = "fees"
    __table_args__ = (UniqueConstraint("student_id", "semester_id", name="uq_fee_term"),
                      CheckConstraint("total_fee >= 0 AND amount_paid >= 0 AND amount_paid <= total_fee", name="ck_fee_amount"),)

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False)
    semester_id = Column(Integer, ForeignKey("semesters.id"), nullable=False)
    total_fee = Column(Numeric(12, 2), nullable=False)
    fee_heads = Column(JSON)
    amount_paid = Column(Numeric(12, 2), default=0, nullable=False)
    payment_date = Column(Date, nullable=True)
    payment_status = Column(SQLEnum(FeeStatus), default=FeeStatus.PENDING, nullable=False)
    receipt_number = Column(String(255), nullable=True)

    student = relationship("Student", back_populates="fees")


class Mark(Base):
    __tablename__ = "marks"
    __table_args__ = (UniqueConstraint("student_id", "subject_id", "assessment_type", name="uq_mark_assessment"),
                      CheckConstraint("marks >= 0 AND maximum_marks > 0 AND marks <= maximum_marks", name="ck_mark_score"),)

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False)
    subject_id = Column(Integer, ForeignKey("subjects.id"), nullable=False)
    assessment_type = Column(SQLEnum(AssessmentType), nullable=False)
    marks = Column(Float, nullable=False)
    maximum_marks = Column(Float, default=30.0, nullable=False)
    is_locked = Column(Boolean, default=False, nullable=False)
    updated_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow)

    student = relationship("Student", back_populates="marks")
    subject = relationship("Subject", back_populates="marks")


class Message(Base):
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, index=True)
    sender_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    receiver_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    subject = Column(String(255), nullable=False)
    content = Column(Text, nullable=False)
    is_read = Column(Boolean, default=False)
    is_grievance = Column(Boolean, default=False)
    grievance_status = Column(SQLEnum(GrievanceStatus), default=GrievanceStatus.OPEN, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class PlacementDrive(Base):
    __tablename__ = "placement_drives"

    id = Column(Integer, primary_key=True, index=True)
    company_name = Column(String(255), nullable=False)
    job_role = Column(String(255), nullable=False)
    eligibility_criteria = Column(Text, nullable=False)
    drive_date = Column(Date, nullable=False)
    application_deadline = Column(Date, nullable=False)
    salary_package = Column(String(255), nullable=False)
    preparation_resources = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class PlacementApplication(Base):
    __tablename__ = "placement_applications"
    __table_args__ = (UniqueConstraint("drive_id", "student_id", name="uq_placement_drive_student"),)

    id = Column(Integer, primary_key=True)
    drive_id = Column(Integer, ForeignKey("placement_drives.id"), nullable=False)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False)
    status = Column(String(255), nullable=False, default="SUBMITTED")
    applied_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class ForumPost(Base):
    __tablename__ = "forum_posts"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), nullable=False)
    content = Column(Text, nullable=False)
    author_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    comments = relationship("ForumComment", back_populates="post", cascade="all, delete-orphan")


class ForumComment(Base):
    __tablename__ = "forum_comments"

    id = Column(Integer, primary_key=True, index=True)
    post_id = Column(Integer, ForeignKey("forum_posts.id"), nullable=False)
    author_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    content = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    post = relationship("ForumPost", back_populates="comments")


class TimetableSlot(Base):
    __tablename__ = "timetable_slots"
    __table_args__ = (Index("ix_slot_faculty_day", "faculty_id", "day_of_week"), Index("ix_slot_cohort", "semester", "branch", "section"),)

    id = Column(Integer, primary_key=True, index=True)
    semester = Column(Integer, nullable=False)
    branch = Column(String(255), nullable=False)
    section = Column(String(255), nullable=False)
    period_number = Column(Integer, default=1)
    subject_code = Column(String(255), nullable=True)
    subject_name = Column(String(255), nullable=False)
    faculty_id = Column(Integer, ForeignKey("faculty.id"), nullable=False)
    subject_id = Column(Integer, ForeignKey("subjects.id"), nullable=False)
    faculty = relationship("Faculty", lazy="joined")

    @property
    def faculty_name(self):
        return self.faculty.full_name
    day_of_week = Column(String(255), nullable=False)
    start_time = Column(String(255), nullable=False)
    end_time = Column(String(255), nullable=False)
    room_number = Column(String(255), nullable=False)


class AcademicMaterial(Base):
    __tablename__ = "academic_materials"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    subject_code = Column(String(255), nullable=False)
    subject_name = Column(String(255), nullable=False)
    uploaded_by_name = Column(String(255), nullable=False)
    file_path = Column(String(255), nullable=True)
    external_link = Column(String(255), nullable=True)
    material_type = Column(SQLEnum(MaterialType), default=MaterialType.NOTE, nullable=False)
    target_year = Column(Integer, nullable=True)  # 1, 2, 3, 4 (None = All years)
    semester_number = Column(Integer, nullable=True)  # 1 to 8 (None = All semesters)
    target_branch = Column(String(255), nullable=True)  # e.g., "Computer Science & Engineering" (None = All branches)
    target_section = Column(String(255), nullable=True)  # e.g., "A", "B" (None = All sections)
    due_date = Column(Date, nullable=True)
    upload_date = Column(Date, default=date.today)


class Notice(Base):
    __tablename__ = "notices"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), nullable=False)
    content = Column(Text, nullable=False)
    category = Column(String(255), default="ACADEMIC")
    posted_by = Column(String(255), nullable=False)
    posted_date = Column(Date, default=date.today)


class PasswordResetCode(Base):
    __tablename__ = "password_reset_codes"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    code = Column(String(255), nullable=False)
    channel = Column(String(255), default="EMAIL")  # 'EMAIL' or 'PHONE'
    destination = Column(String(255), nullable=False)  # email address or phone number
    expires_at = Column(DateTime, nullable=False)
    is_used = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User")




class FeePayment(Base):
    __tablename__ = "fee_payments"
    __table_args__ = (CheckConstraint("amount > 0 AND balance >= 0", name="ck_payment_balance"),)
    id = Column(Integer, primary_key=True)
    fee_id = Column(Integer, ForeignKey("fees.id"), index=True, nullable=False)
    receipt_number = Column(String(64), unique=True, nullable=False)
    payment_reference = Column(String(100), unique=True, nullable=False)
    mode = Column(String(24), nullable=False)
    amount = Column(Numeric(12, 2), nullable=False)
    balance = Column(Numeric(12, 2), nullable=False)
    fee_heads = Column(JSON, nullable=False)
    paid_on = Column(Date, default=date.today, nullable=False)
    recorded_by = Column(Integer, ForeignKey("users.id"))


class StudentApplication(Base):
    __tablename__ = "student_applications"
    __table_args__ = (Index("ix_application_review_queue", "status", "submitted_at", "id"),)
    id = Column(Integer, primary_key=True)
    email = Column(String(254), unique=True, nullable=False)
    usn = Column(String(40), unique=True, nullable=False)
    full_name = Column(String(160), nullable=False)
    password_hash = Column(String(255), nullable=False)
    details = Column(JSON, nullable=False)
    photo = Column(LargeBinary().with_variant(MEDIUMBLOB(), "mysql"))
    status = Column(String(20), index=True, default="PENDING", nullable=False)
    reason = Column(Text)
    submitted_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    resubmission_count = Column(Integer, nullable=False, server_default="0")
    resubmitted_at = Column(DateTime)
    access_failures = Column(Integer, nullable=False, server_default="0")
    access_locked_until = Column(DateTime)
    recovery_digest = Column(String(64))
    recovery_expires_at = Column(DateTime)
    reviewed_at = Column(DateTime)
    reviewed_by = Column(Integer, ForeignKey("users.id"))
    student_id = Column(Integer, ForeignKey("students.id"))


class EmailLog(Base):
    __tablename__ = "email_log"
    __table_args__ = (Index("ix_email_pending", "status", "next_attempt"),)
    id = Column(Integer, primary_key=True)
    dedupe_key = Column(String(255), unique=True, nullable=False)
    recipient = Column(String(254), nullable=False)
    subject = Column(String(255), nullable=False)
    body = Column(Text, nullable=False)
    status = Column(String(20), default="PENDING", nullable=False)
    attempts = Column(Integer, default=0, nullable=False)
    next_attempt = Column(DateTime, default=datetime.utcnow)
    sent_at = Column(DateTime)
    last_error = Column(String(255))
    attendance_id = Column(Integer, ForeignKey("attendance.id"), index=True)


class AuditLog(Base):
    __tablename__ = "audit_log"
    id = Column(Integer, primary_key=True)
    actor_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    action = Column(String(64), index=True, nullable=False)
    target_type = Column(String(50), nullable=False)
    target_id = Column(Integer, nullable=False)
    details = Column(JSON, nullable=False)
    created_at = Column(DateTime, index=True, default=datetime.utcnow, nullable=False)


class WriteLock(Base):
    __tablename__ = "write_locks"
    name = Column(String(40), primary_key=True)
    revision = Column(Integer, default=0, nullable=False)
