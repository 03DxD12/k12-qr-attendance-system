from datetime import date, datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_db, utcnow
from app.core.permissions import require_teacher_or_admin
from app.models.attendance import AttendanceSession, ClassroomAttendanceRecord
from app.models.enums import AttendanceStatus, EnrollmentStatus, SessionStatus, UserRole
from app.models.schedule import Schedule
from app.models.school import Enrollment, TeacherAssignment
from app.models.user import Student, User
from app.services.attendance_engine import calculate_classroom_scan_status, school_today
from app.services.audit_service import log_audit
from app.services.qr_service import resolve_qr_student

router = APIRouter(prefix="/api/v1/classroom-attendance", tags=["Classroom Attendance"])


class OpenSessionRequest(BaseModel):
    section_id: int
    subject_id: int
    school_year_id: int
    schedule_id: Optional[int] = None
    attendance_date: Optional[date] = None


class SessionItem(BaseModel):
    id: int
    section_id: int
    section_name: str
    grade_name: str
    subject_id: int
    subject_code: str
    subject_name: str
    teacher_id: int
    teacher_name: str
    attendance_date: date
    status: SessionStatus
    opened_at: datetime
    closed_at: Optional[datetime] = None


class ClassroomScanRequest(BaseModel):
    qr_payload: str = Field(min_length=8, max_length=512)


class ClassroomManualRequest(BaseModel):
    student_id: int
    status: AttendanceStatus
    remarks: Optional[str] = Field(default=None, max_length=255)


class ClassroomRecordItem(BaseModel):
    id: int
    session_id: int
    student_id: int
    student_number: str
    full_name: str
    status: AttendanceStatus
    time_in: Optional[datetime] = None
    time_out: Optional[datetime] = None
    is_manual: bool
    remarks: Optional[str] = None


def _session_to_item(s: AttendanceSession) -> SessionItem:
    return SessionItem(
        id=s.id,
        section_id=s.section_id,
        section_name=s.section.section_name,
        grade_name=s.section.grade_level.grade_name,
        subject_id=s.subject_id,
        subject_code=s.subject.subject_code,
        subject_name=s.subject.subject_name,
        teacher_id=s.teacher_id,
        teacher_name=s.teacher.full_name,
        attendance_date=s.attendance_date,
        status=s.status,
        opened_at=s.opened_at,
        closed_at=s.closed_at,
    )


def _assert_session_access(session: AttendanceSession, user: User) -> None:
    if user.role in (UserRole.SUPER_ADMIN, UserRole.SCHOOL_ADMIN):
        return
    if not user.teacher or session.teacher_id != user.teacher.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to manage this classroom session",
        )


@router.post("/sessions", response_model=SessionItem, status_code=status.HTTP_201_CREATED)
def open_session(
    payload: OpenSessionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher_or_admin),
) -> SessionItem:
    if current_user.role == UserRole.TEACHER:
        if not current_user.teacher:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Teacher profile required")
        assignment = (
            db.query(TeacherAssignment)
            .filter(
                TeacherAssignment.teacher_id == current_user.teacher.id,
                TeacherAssignment.section_id == payload.section_id,
                TeacherAssignment.subject_id == payload.subject_id,
                TeacherAssignment.school_year_id == payload.school_year_id,
            )
            .first()
        )
        if not assignment:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Teacher is not assigned to this section and subject",
            )
        teacher_id = current_user.teacher.id
    else:
        assignment = (
            db.query(TeacherAssignment)
            .filter(
                TeacherAssignment.section_id == payload.section_id,
                TeacherAssignment.subject_id == payload.subject_id,
                TeacherAssignment.school_year_id == payload.school_year_id,
            )
            .first()
        )
        if not assignment:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No teacher assigned to this section and subject",
            )
        teacher_id = assignment.teacher_id

    target_date = payload.attendance_date or school_today()
    session = AttendanceSession(
        school_year_id=payload.school_year_id,
        teacher_id=teacher_id,
        section_id=payload.section_id,
        subject_id=payload.subject_id,
        schedule_id=payload.schedule_id,
        attendance_date=target_date,
        status=SessionStatus.OPEN,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return _session_to_item(session)


@router.get("/sessions", response_model=list[SessionItem])
def list_sessions(
    attendance_date: Optional[date] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher_or_admin),
) -> list[SessionItem]:
    q = db.query(AttendanceSession)
    if current_user.role == UserRole.TEACHER and current_user.teacher:
        q = q.filter(AttendanceSession.teacher_id == current_user.teacher.id)
    if attendance_date:
        q = q.filter(AttendanceSession.attendance_date == attendance_date)
    rows = q.order_by(AttendanceSession.opened_at.desc()).limit(100).all()
    return [_session_to_item(s) for s in rows]


@router.post("/sessions/{session_id}/scan", response_model=ClassroomRecordItem)
def scan_classroom_qr(
    session_id: int,
    payload: ClassroomScanRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher_or_admin),
) -> ClassroomRecordItem:
    session = db.get(AttendanceSession, session_id)
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attendance session not found")
    _assert_session_access(session, current_user)
    if session.status != SessionStatus.OPEN:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Attendance session is closed")

    student = resolve_qr_student(db, payload.qr_payload)

    # Verify student is actively enrolled in this session's section
    enr = (
        db.query(Enrollment)
        .filter(
            Enrollment.student_id == student.id,
            Enrollment.section_id == session.section_id,
            Enrollment.school_year_id == session.school_year_id,
            Enrollment.status == EnrollmentStatus.ACTIVE,
        )
        .first()
    )
    if not enr:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Student is not enrolled in this class section",
        )

    existing = (
        db.query(ClassroomAttendanceRecord)
        .filter(
            ClassroomAttendanceRecord.session_id == session.id,
            ClassroomAttendanceRecord.student_id == student.id,
        )
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Student attendance already recorded for this class session",
        )

    now = utcnow()
    sched = db.get(Schedule, session.schedule_id) if session.schedule_id else None
    calc_status = calculate_classroom_scan_status(scan_timestamp=now, schedule=sched)

    rec = ClassroomAttendanceRecord(
        session_id=session.id,
        student_id=student.id,
        status=calc_status,
        time_in=now,
        recorded_by_user_id=current_user.id,
        is_manual=False,
    )
    db.add(rec)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Duplicate classroom scan")
    db.refresh(rec)
    return ClassroomRecordItem(
        id=rec.id,
        session_id=rec.session_id,
        student_id=rec.student_id,
        student_number=student.student_number,
        full_name=student.full_name,
        status=rec.status,
        time_in=rec.time_in,
        time_out=rec.time_out,
        is_manual=rec.is_manual,
        remarks=rec.remarks,
    )


@router.post("/sessions/{session_id}/manual", response_model=ClassroomRecordItem)
def manual_classroom_record(
    session_id: int,
    payload: ClassroomManualRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher_or_admin),
) -> ClassroomRecordItem:
    session = db.get(AttendanceSession, session_id)
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attendance session not found")
    _assert_session_access(session, current_user)

    student = db.get(Student, payload.student_id)
    if not student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found")

    rec = (
        db.query(ClassroomAttendanceRecord)
        .filter(
            ClassroomAttendanceRecord.session_id == session.id,
            ClassroomAttendanceRecord.student_id == student.id,
        )
        .first()
    )
    old_status = rec.status.value if rec else None
    if rec:
        rec.status = payload.status
        rec.remarks = payload.remarks
        rec.is_manual = True
        rec.recorded_by_user_id = current_user.id
    else:
        rec = ClassroomAttendanceRecord(
            session_id=session.id,
            student_id=student.id,
            status=payload.status,
            time_in=utcnow() if payload.status in (AttendanceStatus.PRESENT, AttendanceStatus.LATE) else None,
            recorded_by_user_id=current_user.id,
            is_manual=True,
            remarks=payload.remarks,
        )
        db.add(rec)
    db.flush()
    log_audit(
        db,
        actor_user_id=current_user.id,
        action="CLASSROOM_MANUAL_ATTENDANCE",
        entity_type="ClassroomAttendanceRecord",
        entity_id=rec.id,
        old_value={"status": old_status},
        new_value={"status": payload.status.value},
        reason=payload.remarks,
    )
    db.commit()
    db.refresh(rec)
    return ClassroomRecordItem(
        id=rec.id,
        session_id=rec.session_id,
        student_id=rec.student_id,
        student_number=student.student_number,
        full_name=student.full_name,
        status=rec.status,
        time_in=rec.time_in,
        time_out=rec.time_out,
        is_manual=rec.is_manual,
        remarks=rec.remarks,
    )


@router.post("/sessions/{session_id}/close", response_model=SessionItem)
def close_session(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher_or_admin),
) -> SessionItem:
    session = db.get(AttendanceSession, session_id)
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attendance session not found")
    _assert_session_access(session, current_user)
    if session.status == SessionStatus.CLOSED:
        return _session_to_item(session)

    enrolled_ids = {
        e.student_id
        for e in db.query(Enrollment).filter(
            Enrollment.section_id == session.section_id,
            Enrollment.school_year_id == session.school_year_id,
            Enrollment.status == EnrollmentStatus.ACTIVE,
        )
    }
    recorded_ids = {
        r.student_id
        for r in db.query(ClassroomAttendanceRecord).filter(
            ClassroomAttendanceRecord.session_id == session.id
        )
    }
    for sid in enrolled_ids - recorded_ids:
        db.add(
            ClassroomAttendanceRecord(
                session_id=session.id,
                student_id=sid,
                status=AttendanceStatus.ABSENT,
                recorded_by_user_id=current_user.id,
                is_manual=False,
                remarks="Auto-marked absent upon session close",
            )
        )

    session.status = SessionStatus.CLOSED
    session.closed_at = utcnow()
    db.commit()
    db.refresh(session)
    return _session_to_item(session)


@router.get("/sessions/{session_id}/records", response_model=list[ClassroomRecordItem])
def list_session_records(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher_or_admin),
) -> list[ClassroomRecordItem]:
    session = db.get(AttendanceSession, session_id)
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attendance session not found")
    _assert_session_access(session, current_user)
    rows = (
        db.query(ClassroomAttendanceRecord)
        .filter(ClassroomAttendanceRecord.session_id == session.id)
        .order_by(ClassroomAttendanceRecord.updated_at.desc())
        .all()
    )
    return [
        ClassroomRecordItem(
            id=r.id,
            session_id=r.session_id,
            student_id=r.student_id,
            student_number=r.student.student_number,
            full_name=r.student.full_name,
            status=r.status,
            time_in=r.time_in,
            time_out=r.time_out,
            is_manual=r.is_manual,
            remarks=r.remarks,
        )
        for r in rows
    ]

