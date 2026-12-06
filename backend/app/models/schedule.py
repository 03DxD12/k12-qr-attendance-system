from datetime import date, datetime, time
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
    Time,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, utcnow
from app.models.enums import SchoolShift, SpecialScheduleType


class AttendancePolicy(Base):
    __tablename__ = "attendance_policies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    grace_period_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    late_threshold_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
    attendance_cutoff_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=120)
    early_departure_grace_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    require_time_out: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    require_classroom_time_out: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    count_late_as_present: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    count_excused_as_present: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class Schedule(Base):
    __tablename__ = "schedules"
    __table_args__ = (
        Index("ix_schedules_lookup", "school_year_id", "grade_level_id", "section_id", "subject_id"),
        Index("ix_schedules_specific_date", "specific_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    school_year_id: Mapped[int] = mapped_column(
        ForeignKey("school_years.id", ondelete="CASCADE"), nullable=False
    )
    grade_level_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("grade_levels.id", ondelete="CASCADE"), nullable=True
    )
    section_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("sections.id", ondelete="CASCADE"), nullable=True
    )
    subject_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("subjects.id", ondelete="CASCADE"), nullable=True
    )
    policy_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("attendance_policies.id", ondelete="SET NULL"), nullable=True
    )
    school_shift: Mapped[SchoolShift] = mapped_column(
        SAEnum(SchoolShift, native_enum=False), nullable=False, default=SchoolShift.MORNING
    )
    schedule_type: Mapped[SpecialScheduleType] = mapped_column(
        SAEnum(SpecialScheduleType, native_enum=False),
        nullable=False,
        default=SpecialScheduleType.REGULAR,
    )
    specific_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    applicable_days: Mapped[str] = mapped_column(String(40), nullable=False, default="MON,TUE,WED,THU,FRI")
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    official_arrival_time: Mapped[time] = mapped_column(Time, nullable=False)
    grace_period_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    late_threshold_time: Mapped[time] = mapped_column(Time, nullable=False)
    attendance_cutoff_time: Mapped[time] = mapped_column(Time, nullable=False)
    scheduled_dismissal_time: Mapped[time] = mapped_column(Time, nullable=False)
    time_out_window_start: Mapped[Optional[time]] = mapped_column(Time, nullable=True)
    time_out_window_end: Mapped[Optional[time]] = mapped_column(Time, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    policy: Mapped[Optional["AttendancePolicy"]] = relationship()

