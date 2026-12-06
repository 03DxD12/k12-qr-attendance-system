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
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, utcnow
from app.models.enums import (
    AttendanceStatus,
    CorrectionStatus,
    CorrectionTargetType,
    GateEventType,
    SessionStatus,
    SyncStatus,
)


class AttendanceEvent(Base):
    __tablename__ = "attendance_events"
    __table_args__ = (
        Index("ix_att_events_student_date", "student_id", "attendance_date"),
        Index("ix_att_events_date_type", "attendance_date", "event_type"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    attendance_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    event_type: Mapped[GateEventType] = mapped_column(
        SAEnum(GateEventType, native_enum=False), nullable=False
    )
    server_timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    device_timestamp: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    device_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("authorized_devices.id", ondelete="SET NULL"), nullable=True
    )
    recorded_by_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    is_manual: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    manual_reason: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    client_event_id: Mapped[Optional[str]] = mapped_column(String(100), unique=True, nullable=True)
    sync_status: Mapped[SyncStatus] = mapped_column(
        SAEnum(SyncStatus, native_enum=False), nullable=False, default=SyncStatus.SYNCED
    )

    student: Mapped["Student"] = relationship()


class DailyAttendanceSummary(Base):
    __tablename__ = "daily_attendance_summaries"
    __table_args__ = (
        UniqueConstraint("student_id", "attendance_date", name="uq_daily_summary_student_date"),
        Index("ix_daily_summary_date_status", "attendance_date", "calculated_status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    attendance_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    schedule_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("schedules.id", ondelete="SET NULL"), nullable=True
    )
    first_time_in: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_time_out: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    calculated_status: Mapped[AttendanceStatus] = mapped_column(
        SAEnum(AttendanceStatus, native_enum=False),
        nullable=False,
        default=AttendanceStatus.PENDING_VERIFICATION,
    )
    is_manually_overridden: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    notes: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    student: Mapped["Student"] = relationship()
    schedule: Mapped[Optional["Schedule"]] = relationship()


class AttendanceSession(Base):
    __tablename__ = "attendance_sessions"
    __table_args__ = (
        Index("ix_att_sessions_teacher_date", "teacher_id", "attendance_date"),
        Index("ix_att_sessions_section_subject_date", "section_id", "subject_id", "attendance_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    school_year_id: Mapped[int] = mapped_column(
        ForeignKey("school_years.id", ondelete="RESTRICT"), nullable=False
    )
    teacher_id: Mapped[int] = mapped_column(ForeignKey("teachers.id", ondelete="RESTRICT"), nullable=False)
    section_id: Mapped[int] = mapped_column(ForeignKey("sections.id", ondelete="RESTRICT"), nullable=False)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subjects.id", ondelete="RESTRICT"), nullable=False)
    schedule_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("schedules.id", ondelete="SET NULL"), nullable=True
    )
    attendance_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    closed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[SessionStatus] = mapped_column(
        SAEnum(SessionStatus, native_enum=False), nullable=False, default=SessionStatus.OPEN, index=True
    )

    teacher: Mapped["Teacher"] = relationship()
    section: Mapped["Section"] = relationship()
    subject: Mapped["Subject"] = relationship()
    records: Mapped[list["ClassroomAttendanceRecord"]] = relationship(back_populates="session")


class ClassroomAttendanceRecord(Base):
    __tablename__ = "classroom_attendance_records"
    __table_args__ = (
        UniqueConstraint("session_id", "student_id", name="uq_classroom_session_student"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("attendance_sessions.id", ondelete="CASCADE"), nullable=False
    )
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    status: Mapped[AttendanceStatus] = mapped_column(
        SAEnum(AttendanceStatus, native_enum=False), nullable=False, default=AttendanceStatus.PRESENT
    )
    time_in: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    time_out: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    recorded_by_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    is_manual: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    remarks: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    session: Mapped["AttendanceSession"] = relationship(back_populates="records")
    student: Mapped["Student"] = relationship()


class CorrectionRequest(Base):
    __tablename__ = "correction_requests"
    __table_args__ = (Index("ix_corrections_status", "status"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    target_type: Mapped[CorrectionTargetType] = mapped_column(
        SAEnum(CorrectionTargetType, native_enum=False), nullable=False
    )
    target_record_id: Mapped[int] = mapped_column(Integer, nullable=False)
    requested_status: Mapped[AttendanceStatus] = mapped_column(
        SAEnum(AttendanceStatus, native_enum=False), nullable=False
    )
    requested_time_in: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    requested_time_out: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[CorrectionStatus] = mapped_column(
        SAEnum(CorrectionStatus, native_enum=False), nullable=False, default=CorrectionStatus.PENDING
    )
    reviewed_by_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    review_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    student: Mapped["Student"] = relationship()

