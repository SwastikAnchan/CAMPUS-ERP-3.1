"""Additive CampusERP 3 tables. Existing accounts keep their original roles."""

from datetime import datetime
from sqlalchemy.dialects.mysql import LONGBLOB
from sqlalchemy import (
    LargeBinary, CheckConstraint,
    Column,
    Integer,
    String,
    Date,
    DateTime,
    ForeignKey,
    Text,
    UniqueConstraint,
    Boolean,
)
from app.db.database import Base


class Office(Base):
    __tablename__ = "campus_offices"
    user_id = Column(Integer, ForeignKey("users.id"), primary_key=True)
    name = Column(String(32), nullable=False)
    department = Column(String(160))


class Request(Base):
    __tablename__ = "service_requests"
    id = Column(Integer, primary_key=True)
    owner = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    kind = Column(String(45), nullable=False)
    department = Column(String(160), nullable=False, index=True)
    detail = Column(Text, nullable=False)
    start = Column(Date)
    end = Column(Date)
    state = Column(String(20), default="Pending", index=True)
    response = Column(Text)
    reviewer = Column(Integer, ForeignKey("users.id"))
    created = Column(DateTime, default=datetime.utcnow)


class Activity(Base):
    __tablename__ = "campus_activities"
    id = Column(Integer, primary_key=True)
    author = Column(Integer, ForeignKey("users.id"), nullable=False)
    kind = Column(String(35), nullable=False)
    title = Column(String(160), nullable=False)
    detail = Column(Text, nullable=False)
    day = Column(Date, nullable=False, index=True)
    slot_id = Column(Integer, ForeignKey("timetable_slots.id"), index=True)
    maximum = Column(Integer)


class Submission(Base):
    __tablename__ = "assignment_submissions"
    __table_args__ = (UniqueConstraint("activity_id", "student_id"),
                      CheckConstraint("grade IS NULL OR grade >= 0", name="ck_submission_grade"),)
    id = Column(Integer, primary_key=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False)
    activity_id = Column(Integer, ForeignKey("campus_activities.id"), nullable=False)
    body = Column(Text, nullable=False)
    grade = Column(Integer)
    feedback = Column(Text)
    submitted = Column(DateTime, default=datetime.utcnow, nullable=False)


class SessionRecord(Base):
    __tablename__ = "campus_sessions"
    token_id = Column(String(40), primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    created = Column(DateTime, default=datetime.utcnow)
    expires = Column(DateTime, nullable=False)
    revoked = Column(Boolean, nullable=False, default=False)


class TermChoice(Base):
    __tablename__ = "campus_term_choices"
    student_id = Column(Integer, ForeignKey("students.id"), primary_key=True)
    number = Column(Integer, primary_key=True)
    term_id = Column(Integer, ForeignKey("semesters.id"), nullable=False, index=True)


class OTPUse(Base):
    __tablename__ = "campus_otp_use"
    user_id = Column(Integer, ForeignKey("users.id"), primary_key=True)
    counter = Column(Integer, nullable=False)


class AssignmentPDF(Base):
    """Independent of the desk list so fetching a class never loads PDF data."""
    __tablename__ = "assignment_pdfs"
    __table_args__ = (CheckConstraint("length(content) BETWEEN 1 AND 20971520", name="ck_pdf_size"),)
    submission_id = Column(Integer, ForeignKey("assignment_submissions.id", ondelete="CASCADE"), primary_key=True)
    content = Column(LargeBinary().with_variant(LONGBLOB(), "mysql"), nullable=False)
