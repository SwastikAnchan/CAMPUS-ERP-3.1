from sqlalchemy import Boolean, Column, ForeignKey, Integer, JSON, String

from app.db.database import Base


class NMAMCSEFacultyProfile(Base):
    __tablename__ = "nmam_cse_faculty_profiles"

    site_id = Column(String(24), primary_key=True)
    faculty_id = Column(Integer, ForeignKey("faculty.id"), unique=True)
    name = Column(String(255), nullable=False)
    email = Column(String(254), nullable=False)
    designation = Column(String(255), nullable=False)
    directory_only = Column(Boolean, nullable=False, default=False)
    details = Column(JSON, nullable=False)


class NMAMCSECurriculumEntry(Base):
    __tablename__ = "nmam_cse_curriculum"

    entry_id = Column(String(40), primary_key=True)
    semester = Column(Integer, index=True)
    code = Column(String(24), index=True)
    title = Column(String(255), nullable=False)
    category = Column(String(24), nullable=False)
    subject_id = Column(Integer, ForeignKey("subjects.id"))
    details = Column(JSON, nullable=False)
