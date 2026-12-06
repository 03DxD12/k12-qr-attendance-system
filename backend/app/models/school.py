from datetime import date, datetime
from typing import Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum as SAEnum,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, utcnow
from app.models.enums import EnrollmentStatus


class SchoolYear(Base):
    __tablename__ = "school_years"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    year_name: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class GradeLevel(Base):
    __tablename__ = "grade_levels"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    grade_name: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    level_order: Mapped[int] = mapped_column(Integer, unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    sections: Mapped[list["Section"]] = relationship(back_populates="grade_level")


class Section(Base):
    __tablename__ = "sections"
    __table_args__ = (UniqueConstraint("grade_level_id", "section_name", name="uq_grade_section"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    grade_level_id: Mapped[int] = mapped_column(
        ForeignKey("grade_levels.id", ondelete="RESTRICT"), nullable=False
    )
    section_name: Mapped[str] = mapped_column(String(80), nullable=False)
    adviser_teacher_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("teachers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    grade_level: Mapped["GradeLevel"] = relationship(back_populates="sections")
    adviser: Mapped[Optional["Teacher"]] = relationship()


class Subject(Base):
    __tablename__ = "subjects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    subject_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    subject_name: Mapped[str] = mapped_column(String(120), nullable=False)
    grade_level_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("grade_levels.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class Enrollment(Base):
    __tablename__ = "enrollments"
    __table_args__ = (
        Index("ix_enrollments_student_year", "student_id", "school_year_id"),
        Index("ix_enrollments_section_year", "section_id", "school_year_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    section_id: Mapped[int] = mapped_column(ForeignKey("sections.id", ondelete="RESTRICT"), nullable=False)
    school_year_id: Mapped[int] = mapped_column(
        ForeignKey("school_years.id", ondelete="RESTRICT"), nullable=False
    )
    status: Mapped[EnrollmentStatus] = mapped_column(
        SAEnum(EnrollmentStatus, native_enum=False),
        nullable=False,
        default=EnrollmentStatus.ACTIVE,
        index=True,
    )
    enrolled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    student: Mapped["Student"] = relationship(back_populates="enrollments")
    section: Mapped["Section"] = relationship()
    school_year: Mapped["SchoolYear"] = relationship()


class TeacherAssignment(Base):
    __tablename__ = "teacher_assignments"
    __table_args__ = (
        UniqueConstraint(
            "teacher_id",
            "section_id",
            "subject_id",
            "school_year_id",
            name="uq_teacher_section_subject_year",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    teacher_id: Mapped[int] = mapped_column(ForeignKey("teachers.id", ondelete="CASCADE"), nullable=False)
    section_id: Mapped[int] = mapped_column(ForeignKey("sections.id", ondelete="CASCADE"), nullable=False)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False)
    school_year_id: Mapped[int] = mapped_column(
        ForeignKey("school_years.id", ondelete="CASCADE"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    teacher: Mapped["Teacher"] = relationship(back_populates="assignments")
    section: Mapped["Section"] = relationship()
    subject: Mapped["Subject"] = relationship()
    school_year: Mapped["SchoolYear"] = relationship()

