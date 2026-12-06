from datetime import date, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import (
    get_current_user,
    require_admin,
    require_roles,
    require_teacher_or_admin,
)
from app.models.attendance import (
    AttendanceSession,
    ClassroomAttendanceRecord,
    DailyAttendanceSummary,
)
from app.models.enums import AttendanceStatus, EnrollmentStatus, UserRole
from app.models.school import Enrollment, Section, TeacherAssignment
from app.models.user import Student, Teacher, User
from app.services.attendance_engine import school_today
from app.services.gate_attendance_service import get_today_gate_stats
from app.services.reporting_service import (
    compute_attendance_percentage,
    export_rows_csv,
    export_rows_pdf,
    export_rows_xlsx,
    query_daily_report_rows,
)

router = APIRouter(prefix="/api/v1/reports", tags=["Reports & Dashboards"])


@router.get("/dashboard/admin")
def admin_dashboard(
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
) -> dict:
    today = school_today()
    stats = get_today_gate_stats(db, today)
    total_teachers = db.query(Teacher).count()
    total_sections = db.query(Section).count()
    total_classes = db.query(TeacherAssignment).count()

    today_summaries = (
        db.query(DailyAttendanceSummary)
        .filter(DailyAttendanceSummary.attendance_date == today)
        .all()
    )
    pct = compute_attendance_percentage(db, [s.calculated_status for s in today_summaries])

    # 7-day trend
    trend = []
    for offset in range(6, -1, -1):
        d = today - timedelta(days=offset)
        day_rows = (
            db.query(DailyAttendanceSummary)
            .filter(DailyAttendanceSummary.attendance_date == d)
            .all()
        )
        trend.append(
            {
                "date": d.isoformat(),
                "present": sum(1 for r in day_rows if r.calculated_status == AttendanceStatus.PRESENT),
                "late": sum(1 for r in day_rows if r.calculated_status == AttendanceStatus.LATE),
                "absent": sum(1 for r in day_rows if r.calculated_status == AttendanceStatus.ABSENT),
            }
        )

    return {
        "total_students": stats["total_students"],
        "total_teachers": total_teachers,
        "total_sections": total_sections,
        "total_classes": total_classes,
        "present_today": stats["present"],
        "late_today": stats["late"],
        "absent_today": stats["absent"],
        "excused_today": stats["excused"],
        "attendance_percentage": pct,
        "trend": trend,
    }


@router.get("/dashboard/teacher")
def teacher_dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher_or_admin),
) -> dict:
    if not current_user.teacher:
        return {"assignments": [], "recent_sessions": [], "enrolled_count": 0}

    assignments = (
        db.query(TeacherAssignment)
        .filter(TeacherAssignment.teacher_id == current_user.teacher.id)
        .all()
    )
    section_ids = {a.section_id for a in assignments}
    enrolled_count = (
        db.query(Enrollment)
        .filter(Enrollment.section_id.in_(section_ids), Enrollment.status == EnrollmentStatus.ACTIVE)
        .count()
        if section_ids
        else 0
    )
    recent_sessions = (
        db.query(AttendanceSession)
        .filter(AttendanceSession.teacher_id == current_user.teacher.id)
        .order_by(AttendanceSession.opened_at.desc())
        .limit(10)
        .all()
    )
    return {
        "assigned_classes_count": len(assignments),
        "enrolled_students_count": enrolled_count,
        "recent_sessions": [
            {
                "id": s.id,
                "section_name": s.section.section_name,
                "subject_name": s.subject.subject_name,
                "attendance_date": s.attendance_date.isoformat(),
                "status": s.status.value,
            }
            for s in recent_sessions
        ],
    }


@router.get("/dashboard/student")
def student_dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
) -> dict:
    if not current_user.student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student profile not found")

    sid = current_user.student.id
    today = school_today()
    today_summary = (
        db.query(DailyAttendanceSummary)
        .filter(
            DailyAttendanceSummary.student_id == sid,
            DailyAttendanceSummary.attendance_date == today,
        )
        .first()
    )
    history = (
        db.query(DailyAttendanceSummary)
        .filter(DailyAttendanceSummary.student_id == sid)
        .order_by(DailyAttendanceSummary.attendance_date.desc())
        .limit(30)
        .all()
    )
    classroom_records = (
        db.query(ClassroomAttendanceRecord)
        .filter(ClassroomAttendanceRecord.student_id == sid)
        .order_by(ClassroomAttendanceRecord.updated_at.desc())
        .limit(30)
        .all()
    )
    pct = compute_attendance_percentage(db, [h.calculated_status for h in history])

    return {
        "today": {
            "status": today_summary.calculated_status.value if today_summary else "PENDING_VERIFICATION",
            "time_in": today_summary.first_time_in.isoformat()
            if today_summary and today_summary.first_time_in
            else None,
            "time_out": today_summary.last_time_out.isoformat()
            if today_summary and today_summary.last_time_out
            else None,
        },
        "attendance_percentage": pct,
        "daily_history": [
            {
                "id": h.id,
                "date": h.attendance_date.isoformat(),
                "status": h.calculated_status.value,
                "time_in": h.first_time_in.isoformat() if h.first_time_in else None,
                "time_out": h.last_time_out.isoformat() if h.last_time_out else None,
            }
            for h in history
        ],
        "classroom_history": [
            {
                "id": c.id,
                "date": c.session.attendance_date.isoformat(),
                "subject_name": c.session.subject.subject_name,
                "section_name": c.session.section.section_name,
                "status": c.status.value,
            }
            for c in classroom_records
        ],
    }


@router.get("/attendance")
def get_attendance_report(
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    status_filter: Optional[AttendanceStatus] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    if current_user.role == UserRole.STUDENT and current_user.student:
        return query_daily_report_rows(
            db,
            start_date=start_date,
            end_date=end_date,
            status_filter=status_filter,
            student_id=current_user.student.id,
        )
    if current_user.role not in (UserRole.SUPER_ADMIN, UserRole.SCHOOL_ADMIN, UserRole.TEACHER):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
    return query_daily_report_rows(
        db, start_date=start_date, end_date=end_date, status_filter=status_filter
    )


@router.get("/export/{fmt}")
def export_attendance_report(
    fmt: str,
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    status_filter: Optional[AttendanceStatus] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    _: User = Depends(require_teacher_or_admin),
) -> Response:
    rows = query_daily_report_rows(
        db, start_date=start_date, end_date=end_date, status_filter=status_filter
    )
    fmt_lower = fmt.lower()
    if fmt_lower == "csv":
        return Response(
            content=export_rows_csv(rows),
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="attendance_report.csv"'},
        )
    if fmt_lower in ("xlsx", "excel"):
        return Response(
            content=export_rows_xlsx(rows),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": 'attachment; filename="attendance_report.xlsx"'},
        )
    if fmt_lower == "pdf":
        return Response(
            content=export_rows_pdf(rows),
            media_type="application/pdf",
            headers={"Content-Disposition": 'attachment; filename="attendance_report.pdf"'},
        )
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported export format")

