from datetime import datetime
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    Numeric,
    String,
    UniqueConstraint,
)
from app.db.database import Base


class Policy(Base):
    __tablename__ = "exam_policy"
    id = Column(Integer, primary_key=True)
    rules = Column(JSON, nullable=False)


class Score(Base):
    __tablename__ = "exam_scores"
    __table_args__ = (
        UniqueConstraint("student_id", "subject_id", "code"),
        CheckConstraint(
            "maximum > 0 AND ((status='ENTERED' AND score IS NOT NULL AND score BETWEEN 0 AND maximum) OR (status IN ('ABSENT','NOT_ENTERED') AND score IS NULL))",
            name="valid_exam_score",
        ),
        CheckConstraint("scaled IS NULL OR scaled >= 0", name="valid_scaled_score"),
    )
    id = Column(Integer, primary_key=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False)
    subject_id = Column(Integer, ForeignKey("subjects.id"), nullable=False)
    code = Column(String(48), nullable=False)
    maximum = Column(Numeric(12, 4), nullable=False)
    score = Column(Numeric(12, 4))
    scaled = Column(Numeric(12, 4))
    status = Column(String(16), nullable=False)
    locked = Column(Boolean, default=False, nullable=False)
    published = Column(Boolean, default=False, nullable=False)
    legacy_id = Column(Integer, ForeignKey("marks.id"), unique=True)


class Condonation(Base):
    __tablename__ = "condonations"
    student_id = Column(Integer, ForeignKey("students.id"), primary_key=True)
    subject_id = Column(Integer, ForeignKey("subjects.id"), primary_key=True)
    reason = Column(String(500), nullable=False)
    approved_by = Column(Integer, ForeignKey("users.id"))
    approved_at = Column(DateTime)
    requested_at = Column(DateTime, default=datetime.utcnow)


class Release(Base):
    __tablename__ = "exam_releases"
    id = Column(Integer, primary_key=True)
    cohort = Column(String(255), index=True, nullable=False)
    version = Column(Integer, nullable=False)
    state = Column(String(16), nullable=False)
    slot_id = Column(Integer, nullable=False)
    scheduled = Column(DateTime)
    actor = Column(Integer, ForeignKey("users.id"), nullable=False)
    __table_args__ = (UniqueConstraint("cohort", "version"),)


class Card(Base):
    __tablename__ = "exam_cards"
    ref = Column(String(36), primary_key=True)
    release_id = Column(Integer, ForeignKey("exam_releases.id"), nullable=False)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False)
    semester = Column(Integer, nullable=False)
    data = Column(JSON, nullable=False)
    __table_args__ = (UniqueConstraint("release_id", "student_id"),)


class Notification(Base):
    __tablename__ = "exam_notifications"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    content = Column(String(500), nullable=False)
    seen = Column(Boolean, default=False)
    created = Column(DateTime, default=datetime.utcnow)
