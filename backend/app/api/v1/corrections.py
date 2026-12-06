from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db, utcnow
from app.core.permissions import get_current_user, require_roles, require_teacher_or_admin
from app.models.attendance import (
    ClassroomAttendanceRecord,
    CorrectionRequest,
    DailyAttendanceSummary,
)
from app.models.enums import (
    AttendanceStatus,
    CorrectionStatus,
    CorrectionTargetType,
    UserRole,
)
from app.models.system import Notification
from app.models.user import User
from app.services.audit_service import log_audit

router = APIRouter(prefix="/api/v1/corrections", tags=["Attendance Corrections"])


class CorrectionCreateRequest(BaseModel):
    target_type: CorrectionTargetType
    target_record_id: int
    requested_status: AttendanceStatus
    requested_time_in: Optional[datetime] = None
    requested_time_out: Optional[datetime] = None
    reason: str = Field(min_length=5, max_length=1000)


class CorrectionReviewRequest(BaseModel):
    review_notes: Optional[str] = Field(default=None, max_length=500)


class CorrectionItem(BaseModel):
    id: int
    student_id: int
    student_number: str
    student_name: str
    target_type: CorrectionTargetType
    target_record_id: int
    requested_status: AttendanceStatus
    reason: str
    status: CorrectionStatus
    review_notes: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    created_at: datetime


@router.post("/", response_model=CorrectionItem, status_code=status.HTTP_201_CREATED)
def submit_correction(
    payload: CorrectionCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
) -> CorrectionItem:
    if not current_user.student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student profile not found")

    if payload.target_type == CorrectionTargetType.DAILY_SUMMARY:
        rec = db.get(DailyAttendanceSummary, payload.target_record_id)
        if not rec or rec.student_id != current_user.student.id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Daily attendance record not found")
    else:
        rec = db.get(ClassroomAttendanceRecord, payload.target_record_id)
        if not rec or rec.student_id != current_user.student.id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Classroom record not found")

    req = CorrectionRequest(
        student_id=current_user.student.id,
        target_type=payload.target_type,
        target_record_id=payload.target_record_id,
        requested_status=payload.requested_status,
        requested_time_in=payload.requested_time_in,
        requested_time_out=payload.requested_time_out,
        reason=payload.reason.strip(),
        status=CorrectionStatus.PENDING,
    )
    db.add(req)
    db.commit()
    db.refresh(req)
    return CorrectionItem(
        id=req.id,
        student_id=req.student_id,
        student_number=current_user.student.student_number,
        student_name=current_user.student.full_name,
        target_type=req.target_type,
        target_record_id=req.target_record_id,
        requested_status=req.requested_status,
        reason=req.reason,
        status=req.status,
        review_notes=req.review_notes,
        reviewed_at=req.reviewed_at,
        created_at=req.created_at,
    )


@router.get("/", response_model=list[CorrectionItem])
def list_corrections(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[CorrectionItem]:
    q = db.query(CorrectionRequest)
    if current_user.role == UserRole.STUDENT and current_user.student:
        q = q.filter(CorrectionRequest.student_id == current_user.student.id)
    elif current_user.role not in (UserRole.SUPER_ADMIN, UserRole.SCHOOL_ADMIN, UserRole.TEACHER):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    rows = q.order_by(CorrectionRequest.created_at.desc()).all()
    return [
        CorrectionItem(
            id=r.id,
            student_id=r.student_id,
            student_number=r.student.student_number,
            student_name=r.student.full_name,
            target_type=r.target_type,
            target_record_id=r.target_record_id,
            requested_status=r.requested_status,
            reason=r.reason,
            status=r.status,
            review_notes=r.review_notes,
            reviewed_at=r.reviewed_at,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.post("/{correction_id}/approve", response_model=CorrectionItem)
def approve_correction(
    correction_id: int,
    payload: CorrectionReviewRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher_or_admin),
) -> CorrectionItem:
    req = db.get(CorrectionRequest, correction_id)
    if not req:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Correction request not found")
    if req.status != CorrectionStatus.PENDING:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Correction already reviewed")

    if req.target_type == CorrectionTargetType.DAILY_SUMMARY:
        rec = db.get(DailyAttendanceSummary, req.target_record_id)
        if not rec:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target record missing")
        old_val = {
            "status": rec.calculated_status.value,
            "first_time_in": rec.first_time_in.isoformat() if rec.first_time_in else None,
            "last_time_out": rec.last_time_out.isoformat() if rec.last_time_out else None,
        }
        rec.calculated_status = req.requested_status
        if req.requested_time_in:
            rec.first_time_in = req.requested_time_in
        if req.requested_time_out:
            rec.last_time_out = req.requested_time_out
        rec.is_manually_overridden = True
        rec.notes = f"Corrected via request #{req.id}: {req.reason}"
        new_val = {
            "status": rec.calculated_status.value,
            "first_time_in": rec.first_time_in.isoformat() if rec.first_time_in else None,
            "last_time_out": rec.last_time_out.isoformat() if rec.last_time_out else None,
        }
    else:
        rec = db.get(ClassroomAttendanceRecord, req.target_record_id)
        if not rec:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target record missing")
        old_val = {"status": rec.status.value}
        rec.status = req.requested_status
        if req.requested_time_in:
            rec.time_in = req.requested_time_in
        if req.requested_time_out:
            rec.time_out = req.requested_time_out
        rec.is_manual = True
        rec.remarks = f"Corrected via request #{req.id}: {req.reason}"
        new_val = {"status": rec.status.value}

    req.status = CorrectionStatus.APPROVED
    req.reviewed_by_user_id = current_user.id
    req.review_notes = payload.review_notes
    req.reviewed_at = utcnow()

    log_audit(
        db,
        actor_user_id=current_user.id,
        action="ATTENDANCE_CORRECTION_APPROVED",
        entity_type=req.target_type.value,
        entity_id=req.target_record_id,
        old_value=old_val,
        new_value=new_val,
        reason=req.reason,
    )
    if req.student.user_id:
        db.add(
            Notification(
                recipient_user_id=req.student.user_id,
                title="Attendance Correction Approved",
                message=f"Your correction request #{req.id} was approved ({req.requested_status.value}).",
                event_key=f"corr-approved-{req.id}",
            )
        )
    db.commit()
    db.refresh(req)
    return CorrectionItem(
        id=req.id,
        student_id=req.student_id,
        student_number=req.student.student_number,
        student_name=req.student.full_name,
        target_type=req.target_type,
        target_record_id=req.target_record_id,
        requested_status=req.requested_status,
        reason=req.reason,
        status=req.status,
        review_notes=req.review_notes,
        reviewed_at=req.reviewed_at,
        created_at=req.created_at,
    )


@router.post("/{correction_id}/reject", response_model=CorrectionItem)
def reject_correction(
    correction_id: int,
    payload: CorrectionReviewRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher_or_admin),
) -> CorrectionItem:
    req = db.get(CorrectionRequest, correction_id)
    if not req:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Correction request not found")
    if req.status != CorrectionStatus.PENDING:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Correction already reviewed")

    req.status = CorrectionStatus.REJECTED
    req.reviewed_by_user_id = current_user.id
    req.review_notes = payload.review_notes
    req.reviewed_at = utcnow()
    log_audit(
        db,
        actor_user_id=current_user.id,
        action="ATTENDANCE_CORRECTION_REJECTED",
        entity_type="CorrectionRequest",
        entity_id=req.id,
        reason=payload.review_notes,
    )
    if req.student.user_id:
        db.add(
            Notification(
                recipient_user_id=req.student.user_id,
                title="Attendance Correction Rejected",
                message=f"Your correction request #{req.id} was rejected.",
                event_key=f"corr-rejected-{req.id}",
            )
        )
    db.commit()
    db.refresh(req)
    return CorrectionItem(
        id=req.id,
        student_id=req.student_id,
        student_number=req.student.student_number,
        student_name=req.student.full_name,
        target_type=req.target_type,
        target_record_id=req.target_record_id,
        requested_status=req.requested_status,
        reason=req.reason,
        status=req.status,
        review_notes=req.review_notes,
        reviewed_at=req.reviewed_at,
        created_at=req.created_at,
    )

