from datetime import date, datetime
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import utcnow
from app.models.attendance import AttendanceEvent, DailyAttendanceSummary
from app.models.enums import (
    AttendanceStatus,
    EnrollmentStatus,
    GateEventType,
    SyncStatus,
    VerificationStatus,
)
from app.models.school import Enrollment
from app.models.system import Notification
from app.models.user import AuthorizedDevice, Student, StudentGuardian
from app.services.attendance_engine import (
    recompute_daily_summary,
    school_today,
    to_school_local,
)
from app.services.audit_service import log_audit
from app.services.qr_service import resolve_qr_student


def _notify_gate_event(
    db: Session,
    *,
    student: Student,
    event_type: GateEventType,
    calc_status: AttendanceStatus,
    event_id: int,
    local_dt: datetime,
) -> None:
    time_str = local_dt.strftime("%I:%M %p")
    title = f"School {event_type.value.replace('_', ' ').title()}"
    message = f"{student.full_name} recorded {event_type.value.replace('_', ' ')} at {time_str} ({calc_status.value})."

    if student.user_id:
        key = f"gate-{event_id}-student-{student.user_id}"
        if not db.query(Notification).filter(Notification.event_key == key).first():
            db.add(
                Notification(
                    recipient_user_id=student.user_id,
                    title=title,
                    message=message,
                    event_key=key,
                )
            )

    verified_links = (
        db.query(StudentGuardian)
        .filter(
            StudentGuardian.student_id == student.id,
            StudentGuardian.verification_status == VerificationStatus.VERIFIED,
        )
        .all()
    )
    for link in verified_links:
        p_user_id = link.guardian.user_id
        key = f"gate-{event_id}-parent-{p_user_id}"
        if not db.query(Notification).filter(Notification.event_key == key).first():
            db.add(
                Notification(
                    recipient_user_id=p_user_id,
                    title=title,
                    message=message,
                    event_key=key,
                )
            )


def process_gate_event(
    db: Session,
    *,
    student: Student,
    event_type: GateEventType,
    recorded_by_user_id: Optional[int],
    device: Optional[AuthorizedDevice] = None,
    device_timestamp: Optional[datetime] = None,
    is_manual: bool = False,
    manual_reason: Optional[str] = None,
    client_event_id: Optional[str] = None,
    server_ts_override: Optional[datetime] = None,
) -> tuple[AttendanceEvent, DailyAttendanceSummary]:
    if client_event_id:
        existing_evt = (
            db.query(AttendanceEvent)
            .filter(AttendanceEvent.client_event_id == client_event_id)
            .first()
        )
        if existing_evt:
            summary = recompute_daily_summary(
                db, student_id=student.id, target_date=existing_evt.attendance_date
            )
            return existing_evt, summary

    active_enr = (
        db.query(Enrollment)
        .filter(Enrollment.student_id == student.id, Enrollment.status == EnrollmentStatus.ACTIVE)
        .first()
    )
    if not active_enr:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Student does not have an active enrollment",
        )

    server_ts = server_ts_override or utcnow()
    local_dt = to_school_local(server_ts)
    target_date: date = local_dt.date()

    todays_events = (
        db.query(AttendanceEvent)
        .filter(
            AttendanceEvent.student_id == student.id,
            AttendanceEvent.attendance_date == target_date,
        )
        .order_by(AttendanceEvent.server_timestamp.asc(), AttendanceEvent.id.asc())
        .all()
    )

    last_type = todays_events[-1].event_type if todays_events else None

    if last_type is None:
        if event_type != GateEventType.TIME_IN:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot record departure or re-entry without an existing Time-In today",
            )
    elif last_type in (GateEventType.TIME_IN, GateEventType.RE_ENTRY):
        if event_type in (GateEventType.TIME_IN, GateEventType.RE_ENTRY):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Duplicate Time-In: student is already checked in on campus",
            )
    elif last_type == GateEventType.TEMP_OUT:
        if event_type == GateEventType.TIME_IN:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Student has an active temporary departure; use Re-entry mode",
            )
        if event_type == GateEventType.TEMP_OUT:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Student is already marked temporarily out",
            )
    elif last_type == GateEventType.TIME_OUT:
        if event_type in (GateEventType.TIME_OUT, GateEventType.TEMP_OUT):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Duplicate Time-Out: student has already timed out today",
            )
        if event_type == GateEventType.TIME_IN and not is_manual:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Student already completed Time-Out today; use Re-entry or manual override",
            )

    evt = AttendanceEvent(
        student_id=student.id,
        attendance_date=target_date,
        event_type=event_type,
        server_timestamp=server_ts,
        device_timestamp=device_timestamp,
        device_id=device.id if device else None,
        recorded_by_user_id=recorded_by_user_id,
        is_manual=is_manual,
        manual_reason=manual_reason,
        client_event_id=client_event_id,
        sync_status=SyncStatus.SYNCED,
    )
    db.add(evt)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Duplicate attendance event detected",
        )

    summary = recompute_daily_summary(
        db,
        student_id=student.id,
        target_date=target_date,
        reference_now_local=local_dt,
    )
    _notify_gate_event(
        db,
        student=student,
        event_type=event_type,
        calc_status=summary.calculated_status,
        event_id=evt.id,
        local_dt=local_dt,
    )
    if is_manual:
        log_audit(
            db,
            actor_user_id=recorded_by_user_id,
            action="MANUAL_GATE_ATTENDANCE",
            entity_type="AttendanceEvent",
            entity_id=evt.id,
            new_value={"student_id": student.id, "event_type": event_type.value},
            reason=manual_reason,
        )
    return evt, summary


def scan_gate_qr(
    db: Session,
    *,
    qr_payload: str,
    event_type: GateEventType,
    recorded_by_user_id: Optional[int],
    device: Optional[AuthorizedDevice] = None,
    device_timestamp: Optional[datetime] = None,
    client_event_id: Optional[str] = None,
) -> tuple[Student, AttendanceEvent, DailyAttendanceSummary]:
    student = resolve_qr_student(db, qr_payload)
    evt, summary = process_gate_event(
        db,
        student=student,
        event_type=event_type,
        recorded_by_user_id=recorded_by_user_id,
        device=device,
        device_timestamp=device_timestamp,
        client_event_id=client_event_id,
    )
    return student, evt, summary


def get_today_gate_stats(db: Session, target_date: Optional[date] = None) -> dict[str, int]:
    d = target_date or school_today()
    summaries = (
        db.query(DailyAttendanceSummary)
        .filter(DailyAttendanceSummary.attendance_date == d)
        .all()
    )
    total_active = (
        db.query(Enrollment).filter(Enrollment.status == EnrollmentStatus.ACTIVE).count()
    )
    present = sum(1 for s in summaries if s.calculated_status == AttendanceStatus.PRESENT)
    late = sum(1 for s in summaries if s.calculated_status == AttendanceStatus.LATE)
    excused = sum(1 for s in summaries if s.calculated_status == AttendanceStatus.EXCUSED)
    incomplete = sum(1 for s in summaries if s.calculated_status == AttendanceStatus.INCOMPLETE)
    early_dep = sum(1 for s in summaries if s.calculated_status == AttendanceStatus.EARLY_DEPARTURE)
    recorded_ids = {s.student_id for s in summaries if s.first_time_in is not None}
    absent = max(0, total_active - len(recorded_ids) - excused)
    return {
        "total_students": total_active,
        "present": present,
        "late": late,
        "absent": absent,
        "excused": excused,
        "incomplete": incomplete,
        "early_departure": early_dep,
    }

