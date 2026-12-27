from sqlalchemy import (
    Column, CheckConstraint,
    ForeignKey,
    Integer,
    String,
    DateTime,
    UniqueConstraint,
    Date,
)
from app.db.database import Base


class Portal(Base):
    __tablename__ = "portal_sessions"
    sid = Column(String(40), ForeignKey("campus_sessions.token_id"), primary_key=True)
    scope = Column(String(24), nullable=False)
    refresh = Column(String(64), unique=True)


class Review(Base):
    __tablename__ = "cie_reviews"
    subject = Column(Integer, ForeignKey("subjects.id"), primary_key=True)
    section = Column(String(20), primary_key=True)
    state = Column(String(20), nullable=False)
    actor = Column(Integer, ForeignKey("users.id"), nullable=False)
    note = Column(String(400))
    fingerprint = Column(String(64))


class Lab(Base):
    __tablename__ = "lab_blocks"
    __table_args__ = (
        CheckConstraint("batch > 0 AND period BETWEEN 1 AND 15 AND `lead` <> assistant", name="ck_lab_staff_period"),
    )
    id = Column(Integer, primary_key=True)
    slot = Column(Integer, ForeignKey("timetable_slots.id"), nullable=False, index=True)
    batch = Column(Integer, nullable=False)
    room = Column(String(80), nullable=False)
    lead = Column(Integer, ForeignKey("faculty.id"), nullable=False)
    assistant = Column(Integer, ForeignKey("faculty.id"), nullable=False)
    day = Column(String(12), nullable=False)
    start = Column(String(5), nullable=False)
    end = Column(String(5), nullable=False)
    period = Column(Integer, nullable=False)


class Member(Base):
    __tablename__ = "lab_members"
    lab = Column(Integer, ForeignKey("lab_blocks.id"), primary_key=True)
    student = Column(Integer, ForeignKey("students.id"), primary_key=True)


class LabHour(Base):
    __tablename__ = "lab_hours"
    attendance = Column(Integer, ForeignKey("attendance.id"), primary_key=True)
    lab = Column(Integer, ForeignKey("lab_blocks.id"), nullable=False, index=True)


class Room(Base):
    __tablename__ = "lab_rooms"
    name = Column(String(80), primary_key=True)
    capacity = Column(Integer, nullable=False)


class LectureGroup(Base):
    __tablename__ = "lecture_groups"
    slot_id = Column(Integer, ForeignKey("timetable_slots.id"), primary_key=True)
    batch = Column(Integer, nullable=False)


class LectureGroupMember(Base):
    __tablename__ = "lecture_group_members"
    slot_id = Column(Integer, ForeignKey("lecture_groups.slot_id"), primary_key=True)
    student_id = Column(Integer, ForeignKey("students.id"), primary_key=True, index=True)
