import csv
import io
from datetime import date
from typing import Optional

from openpyxl import Workbook
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet
from sqlalchemy.orm import Session

from app.models.attendance import ClassroomAttendanceRecord, DailyAttendanceSummary
from app.models.enums import AttendanceStatus
from app.services.attendance_engine import get_default_policy


def compute_attendance_percentage(db: Session, statuses: list[AttendanceStatus]) -> float:
    if not statuses:
        return 0.0
    policy = get_default_policy(db)
    counted = 0.0
    for st in statuses:
        if st == AttendanceStatus.PRESENT:
            counted += 1.0
        elif st == AttendanceStatus.LATE and policy.count_late_as_present:
            counted += 1.0
        elif st == AttendanceStatus.EXCUSED and policy.count_excused_as_present:
            counted += 1.0
        elif st == AttendanceStatus.HALF_DAY:
            counted += 0.5
    return round((counted / len(statuses)) * 100.0, 2)


def query_daily_report_rows(
    db: Session,
    *,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    status_filter: Optional[AttendanceStatus] = None,
    student_id: Optional[int] = None,
) -> list[dict]:
    q = db.query(DailyAttendanceSummary)
    if start_date:
        q = q.filter(DailyAttendanceSummary.attendance_date >= start_date)
    if end_date:
        q = q.filter(DailyAttendanceSummary.attendance_date <= end_date)
    if status_filter:
        q = q.filter(DailyAttendanceSummary.calculated_status == status_filter)
    if student_id:
        q = q.filter(DailyAttendanceSummary.student_id == student_id)

    rows = q.order_by(DailyAttendanceSummary.attendance_date.desc()).all()
    return [
        {
            "id": r.id,
            "date": r.attendance_date.isoformat(),
            "student_id": r.student_id,
            "student_number": r.student.student_number,
            "student_name": r.student.full_name,
            "time_in": r.first_time_in.isoformat() if r.first_time_in else "-",
            "time_out": r.last_time_out.isoformat() if r.last_time_out else "-",
            "status": r.calculated_status.value,
        }
        for r in rows
    ]


def export_rows_csv(rows: list[dict]) -> bytes:
    buf = io.StringIO()
    headers = ["Date", "Student Number", "Student Name", "Time-In", "Time-Out", "Status"]
    writer = csv.writer(buf)
    writer.writerow(headers)
    for r in rows:
        writer.writerow([r["date"], r["student_number"], r["student_name"], r["time_in"], r["time_out"], r["status"]])
    return buf.getvalue().encode("utf-8")


def export_rows_xlsx(rows: list[dict]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Attendance Report"
    ws.append(["Date", "Student Number", "Student Name", "Time-In", "Time-Out", "Status"])
    for r in rows:
        ws.append([r["date"], r["student_number"], r["student_name"], r["time_in"], r["time_out"], r["status"]])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def export_rows_pdf(rows: list[dict], title: str = "K-12 Attendance Report") -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter)
    styles = getSampleStyleSheet()
    elements = [Paragraph(title, styles["Title"]), Spacer(1, 12)]

    data = [["Date", "Student No.", "Student Name", "Time-In", "Time-Out", "Status"]]
    for r in rows[:200]:
        data.append([r["date"], r["student_number"], r["student_name"], r["time_in"][:19], r["time_out"][:19], r["status"]])

    table = Table(data, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
            ]
        )
    )
    elements.append(table)
    doc.build(elements)
    return buf.getvalue()

