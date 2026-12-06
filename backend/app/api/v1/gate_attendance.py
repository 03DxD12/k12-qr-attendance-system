from datetime import date, datetime
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import (
    _extract_token,
    get_optional_authorized_device,
    require_gate_personnel,
)
from app.core.security import decode_access_token
from app.models.attendance import AttendanceEvent, DailyAttendanceSummary
from app.models.enums import AccountStatus, AttendanceStatus, EnrollmentStatus, GateEventType, UserRole
from app.models.school import Enrollment
from app.models.user import AuthorizedDevice, Student, User
from app.services.attendance_engine import school_today
from app.services.gate_attendance_service import (
    get_today_gate_stats,
    process_gate_event,
    scan_gate_qr,
)

router = APIRouter(prefix="/api/v1/gate-attendance", tags=["Daily School Attendance"])


class GateScanRequest(BaseModel):
    qr_payload: str = Field(min_length=8, max_length=512)
    event_type: GateEventType = GateEventType.TIME_IN
    device_timestamp: Optional[datetime] = None
    client_event_id: Optional[str] = Field(default=None, max_length=100)


class ManualGateRequest(BaseModel):
    student_number: str = Field(min_length=2, max_length=50)
    event_type: GateEventType = GateEventType.TIME_IN
    reason: str = Field(min_length=3, max_length=255)


class GateScanResponse(BaseModel):
    student_id: int
    student_number: str
    full_name: str
    grade_level: Optional[str] = None
    section: Optional[str] = None
    has_photo: bool = False
    event_id: int
    event_type: GateEventType
    server_timestamp: datetime
    calculated_status: AttendanceStatus
    first_time_in: Optional[datetime] = None
    last_time_out: Optional[datetime] = None


class OfflineSyncBatchRequest(BaseModel):
    events: list[GateScanRequest]


class OfflineSyncItemResult(BaseModel):
    client_event_id: Optional[str]
    status: str
    detail: Optional[str] = None
    student_number: Optional[str] = None


def _build_scan_response(
    db: Session, student: Student, evt: AttendanceEvent, summary: DailyAttendanceSummary
) -> GateScanResponse:
    enr = (
        db.query(Enrollment)
        .filter(Enrollment.student_id == student.id, Enrollment.status == EnrollmentStatus.ACTIVE)
        .first()
    )
    return GateScanResponse(
        student_id=student.id,
        student_number=student.student_number,
        full_name=student.full_name,
        grade_level=enr.section.grade_level.grade_name if enr else None,
        section=enr.section.section_name if enr else None,
        has_photo=bool(student.photo_path),
        event_id=evt.id,
        event_type=evt.event_type,
        server_timestamp=evt.server_timestamp,
        calculated_status=summary.calculated_status,
        first_time_in=summary.first_time_in,
        last_time_out=summary.last_time_out,
    )


def _resolve_gate_actor(
    request: Request,
    authorization: Optional[str] = Header(default=None),
    device: Optional[AuthorizedDevice] = Depends(get_optional_authorized_device),
    db: Session = Depends(get_db),
) -> tuple[Optional[User], Optional[AuthorizedDevice]]:
    token = _extract_token(request, authorization)
    if token:
        payload = decode_access_token(token)
        if payload and "sub" in payload:
            user = db.get(User, int(payload["sub"]))
            if user and user.status == AccountStatus.ACTIVE:
                if user.role not in (
                    UserRole.SUPER_ADMIN,
                    UserRole.SCHOOL_ADMIN,
                    UserRole.ATTENDANCE_PERSONNEL,
                ):
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Insufficient permissions for gate scanning",
                    )
                return user, device
    if device is not None:
        return None, device
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Sign in as Gate Personnel or provide an Authorized Device Token",
    )


@router.post("/scan", response_model=GateScanResponse)
def scan_qr_at_gate(
    payload: GateScanRequest,
    db: Session = Depends(get_db),
    actor: tuple[Optional[User], Optional[AuthorizedDevice]] = Depends(_resolve_gate_actor),
) -> GateScanResponse:
    current_user, device = actor
    student, evt, summary = scan_gate_qr(
        db,
        qr_payload=payload.qr_payload,
        event_type=payload.event_type,
        recorded_by_user_id=current_user.id if current_user else None,
        device=device,
        device_timestamp=payload.device_timestamp,
        client_event_id=payload.client_event_id,
    )
    db.commit()
    return _build_scan_response(db, student, evt, summary)


@router.post("/manual", response_model=GateScanResponse)
def manual_gate_attendance(
    payload: ManualGateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_gate_personnel),
) -> GateScanResponse:
    student = (
        db.query(Student).filter(Student.student_number == payload.student_number.strip()).first()
    )
    if not student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found")
    evt, summary = process_gate_event(
        db,
        student=student,
        event_type=payload.event_type,
        recorded_by_user_id=current_user.id,
        is_manual=True,
        manual_reason=payload.reason,
    )
    db.commit()
    return _build_scan_response(db, student, evt, summary)


@router.post("/sync", response_model=list[OfflineSyncItemResult])
def sync_offline_gate_events(
    payload: OfflineSyncBatchRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_gate_personnel),
    device: Optional[AuthorizedDevice] = Depends(get_optional_authorized_device),
) -> list[OfflineSyncItemResult]:
    results: list[OfflineSyncItemResult] = []
    for item in payload.events:
        try:
            student, _, _ = scan_gate_qr(
                db,
                qr_payload=item.qr_payload,
                event_type=item.event_type,
                recorded_by_user_id=current_user.id,
                device=device,
                device_timestamp=item.device_timestamp,
                client_event_id=item.client_event_id,
            )
            db.commit()
            results.append(
                OfflineSyncItemResult(
                    client_event_id=item.client_event_id,
                    status="SYNCED",
                    student_number=student.student_number,
                )
            )
        except HTTPException as exc:
            db.rollback()
            results.append(
                OfflineSyncItemResult(
                    client_event_id=item.client_event_id,
                    status="CONFLICT",
                    detail=str(exc.detail),
                )
            )
    return results


@router.get("/today")
def get_today_gate_attendance(
    attendance_date: Optional[date] = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_gate_personnel),
) -> dict:
    d = attendance_date or school_today()
    stats = get_today_gate_stats(db, d)
    events = (
        db.query(AttendanceEvent)
        .filter(AttendanceEvent.attendance_date == d)
        .order_by(AttendanceEvent.server_timestamp.desc())
        .limit(50)
        .all()
    )
    summaries = (
        db.query(DailyAttendanceSummary)
        .filter(DailyAttendanceSummary.attendance_date == d)
        .order_by(DailyAttendanceSummary.updated_at.desc())
        .all()
    )
    return {
        "date": d.isoformat(),
        "stats": stats,
        "recent_events": [
            {
                "id": e.id,
                "student_id": e.student_id,
                "student_number": e.student.student_number,
                "full_name": e.student.full_name,
                "event_type": e.event_type.value,
                "server_timestamp": e.server_timestamp.isoformat(),
                "is_manual": e.is_manual,
            }
            for e in events
        ],
        "summaries": [
            {
                "id": s.id,
                "student_id": s.student_id,
                "student_number": s.student.student_number,
                "full_name": s.student.full_name,
                "calculated_status": s.calculated_status.value,
                "first_time_in": s.first_time_in.isoformat() if s.first_time_in else None,
                "last_time_out": s.last_time_out.isoformat() if s.last_time_out else None,
            }
            for s in summaries
        ],
    }

