from datetime import date, datetime, time, timedelta
from typing import Optional

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.attendance import AttendanceEvent, DailyAttendanceSummary
from app.models.enums import (
    AttendanceStatus,
    EnrollmentStatus,
    GateEventType,
    SpecialScheduleType,
)
from app.models.schedule import AttendancePolicy, Schedule
from app.models.school import Enrollment

settings = get_settings()

WEEKDAY_MAP = {
    0: "MON",
    1: "TUE",
    2: "WED",
    3: "THU",
    4: "FRI",
    5: "SAT",
    6: "SUN",
}


def to_school_local(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        from datetime import timezone

        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(settings.tz)


def school_today() -> date:
    return datetime.now(settings.tz).date()


def school_now_local() -> datetime:
    return datetime.now(settings.tz)


def get_default_policy(db: Session) -> AttendancePolicy:
    policy = db.query(AttendancePolicy).filter(AttendancePolicy.is_default.is_(True)).first()
    if policy:
        return policy
    policy = db.query(AttendancePolicy).first()
    if policy:
        return policy
    policy = AttendancePolicy(
        name="Default K-12 Policy",
        grace_period_minutes=10,
        late_threshold_minutes=15,
        attendance_cutoff_minutes=120,
        early_departure_grace_minutes=10,
        require_time_out=True,
        require_classroom_time_out=False,
        count_late_as_present=True,
        count_excused_as_present=False,
        is_default=True,
    )
    db.add(policy)
    db.flush()
    return policy


def find_applicable_gate_schedule(
    db: Session,
    *,
    student_id: int,
    target_date: date,
) -> Optional[Schedule]:
    active_enr = (
        db.query(Enrollment)
        .filter(Enrollment.student_id == student_id, Enrollment.status == EnrollmentStatus.ACTIVE)
        .first()
    )
    section_id = active_enr.section_id if active_enr else None
    grade_level_id = active_enr.section.grade_level_id if active_enr else None
    school_year_id = active_enr.school_year_id if active_enr else None

    q = db.query(Schedule).filter(Schedule.is_active.is_(True), Schedule.subject_id.is_(None))
    if school_year_id:
        q = q.filter(Schedule.school_year_id == school_year_id)

    candidates = q.all()
    day_code = WEEKDAY_MAP[target_date.weekday()]

    # 1. Specific-date schedule (holiday, suspension, exam, half-day, special)
    specific = [s for s in candidates if s.specific_date == target_date]
    for scope_filter in (
        lambda s: section_id is not None and s.section_id == section_id,
        lambda s: grade_level_id is not None and s.grade_level_id == grade_level_id and s.section_id is None,
        lambda s: s.grade_level_id is None and s.section_id is None,
    ):
        for s in specific:
            if scope_filter(s):
                return s

    # 2. Recurring weekday schedule
    recurring = [
        s
        for s in candidates
        if s.specific_date is None and day_code in [d.strip().upper() for d in s.applicable_days.split(",")]
    ]
    for scope_filter in (
        lambda s: section_id is not None and s.section_id == section_id,
        lambda s: grade_level_id is not None and s.grade_level_id == grade_level_id and s.section_id is None,
        lambda s: s.grade_level_id is None and s.section_id is None,
    ):
        for s in recurring:
            if scope_filter(s):
                return s

    return None


def _subtract_minutes(t: time, minutes: int) -> time:
    dt = datetime.combine(date(2000, 1, 1), t) - timedelta(minutes=minutes)
    return dt.time()


def evaluate_daily_status(
    *,
    events: list[AttendanceEvent],
    schedule: Optional[Schedule],
    policy: AttendancePolicy,
    target_date: date,
    reference_now_local: Optional[datetime] = None,
) -> tuple[Optional[datetime], Optional[datetime], AttendanceStatus]:
    now_local = reference_now_local or school_now_local()

    ordered = sorted(events, key=lambda e: to_school_local(e.server_timestamp))
    time_ins = [e for e in ordered if e.event_type == GateEventType.TIME_IN]
    time_outs = [e for e in ordered if e.event_type == GateEventType.TIME_OUT]

    first_in = time_ins[0].server_timestamp if time_ins else None
    last_out = time_outs[-1].server_timestamp if time_outs else None

    if schedule and schedule.schedule_type in (
        SpecialScheduleType.HOLIDAY,
        SpecialScheduleType.SUSPENSION,
    ):
        return first_in, last_out, AttendanceStatus.EXCUSED

    if first_in is None:
        if schedule and (
            now_local.date() > target_date
            or (now_local.date() == target_date and now_local.time() > schedule.attendance_cutoff_time)
        ):
            return None, None, AttendanceStatus.ABSENT
        return None, None, AttendanceStatus.PENDING_VERIFICATION

    local_in = to_school_local(first_in)
    is_late = False
    if schedule:
        is_late = local_in.time() > schedule.late_threshold_time

    if schedule and schedule.schedule_type == SpecialScheduleType.HALF_DAY:
        return first_in, last_out, AttendanceStatus.HALF_DAY

    if last_out is not None:
        local_out = to_school_local(last_out)
        if schedule:
            grace_min = policy.early_departure_grace_minutes
            earliest_ok = _subtract_minutes(schedule.scheduled_dismissal_time, grace_min)
            if local_out.time() < earliest_ok:
                return first_in, last_out, AttendanceStatus.EARLY_DEPARTURE
        return first_in, last_out, AttendanceStatus.LATE if is_late else AttendanceStatus.PRESENT

    # No final TIME_OUT yet
    if policy.require_time_out and schedule:
        window_end = schedule.time_out_window_end or schedule.scheduled_dismissal_time
        if now_local.date() > target_date or (
            now_local.date() == target_date and now_local.time() > window_end
        ):
            return first_in, None, AttendanceStatus.INCOMPLETE

    return first_in, None, AttendanceStatus.LATE if is_late else AttendanceStatus.PRESENT


def recompute_daily_summary(
    db: Session,
    *,
    student_id: int,
    target_date: date,
    reference_now_local: Optional[datetime] = None,
) -> DailyAttendanceSummary:
    summary = (
        db.query(DailyAttendanceSummary)
        .filter(
            DailyAttendanceSummary.student_id == student_id,
            DailyAttendanceSummary.attendance_date == target_date,
        )
        .first()
    )
    if summary and summary.is_manually_overridden:
        return summary

    events = (
        db.query(AttendanceEvent)
        .filter(
            AttendanceEvent.student_id == student_id,
            AttendanceEvent.attendance_date == target_date,
        )
        .order_by(AttendanceEvent.server_timestamp.asc())
        .all()
    )
    schedule = find_applicable_gate_schedule(db, student_id=student_id, target_date=target_date)
    policy = schedule.policy if (schedule and schedule.policy) else get_default_policy(db)

    first_in, last_out, calc_status = evaluate_daily_status(
        events=events,
        schedule=schedule,
        policy=policy,
        target_date=target_date,
        reference_now_local=reference_now_local,
    )

    if not summary:
        summary = DailyAttendanceSummary(
            student_id=student_id,
            attendance_date=target_date,
            schedule_id=schedule.id if schedule else None,
            first_time_in=first_in,
            last_time_out=last_out,
            calculated_status=calc_status,
        )
        db.add(summary)
    else:
        summary.schedule_id = schedule.id if schedule else None
        summary.first_time_in = first_in
        summary.last_time_out = last_out
        summary.calculated_status = calc_status

    db.flush()
    return summary


def calculate_classroom_scan_status(
    *,
    scan_timestamp: datetime,
    schedule: Optional[Schedule],
) -> AttendanceStatus:
    if not schedule:
        return AttendanceStatus.PRESENT
    local_dt = to_school_local(scan_timestamp)
    if local_dt.time() > schedule.late_threshold_time:
        return AttendanceStatus.LATE
    return AttendanceStatus.PRESENT
