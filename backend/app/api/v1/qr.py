from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import get_current_user, require_admin, require_roles, require_teacher_or_admin
from app.models.enums import EnrollmentStatus, QRStatus, UserRole
from app.models.qr import StudentQRCode
from app.models.school import Enrollment, TeacherAssignment
from app.models.user import Student, User
from app.services.audit_service import log_audit
from app.services.qr_service import issue_qr_for_student, render_qr_png_bytes, revoke_qr_for_student

router = APIRouter(prefix="/api/v1/qr", tags=["QR Codes"])


class QRMetadataResponse(BaseModel):
    student_id: int
    student_number: str
    full_name: str
    grade_level: Optional[str] = None
    section: Optional[str] = None
    qr_status: Optional[QRStatus] = None
    issued_at: Optional[datetime] = None
    has_photo: bool = False


class QRHistoryItem(BaseModel):
    id: int
    status: QRStatus
    issued_at: datetime
    revoked_at: Optional[datetime] = None
    revoke_reason: Optional[str] = None


class QRRevokeRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=255)


def _student_qr_metadata(db: Session, student: Student) -> QRMetadataResponse:
    active_qr = (
        db.query(StudentQRCode)
        .filter(StudentQRCode.student_id == student.id, StudentQRCode.status == QRStatus.ACTIVE)
        .first()
    )
    active_enr = (
        db.query(Enrollment)
        .filter(Enrollment.student_id == student.id, Enrollment.status == EnrollmentStatus.ACTIVE)
        .first()
    )
    return QRMetadataResponse(
        student_id=student.id,
        student_number=student.student_number,
        full_name=student.full_name,
        grade_level=active_enr.section.grade_level.grade_name if active_enr else None,
        section=active_enr.section.section_name if active_enr else None,
        qr_status=active_qr.status if active_qr else None,
        issued_at=active_qr.issued_at if active_qr else None,
        has_photo=bool(student.photo_path),
    )


@router.get("/my-qr", response_model=QRMetadataResponse)
def get_my_qr(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
) -> QRMetadataResponse:
    if not current_user.student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student profile not found")
    return _student_qr_metadata(db, current_user.student)


@router.get("/my-qr/image")
def get_my_qr_image(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
) -> Response:
    if not current_user.student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student profile not found")
    active_qr = (
        db.query(StudentQRCode)
        .filter(
            StudentQRCode.student_id == current_user.student.id,
            StudentQRCode.status == QRStatus.ACTIVE,
        )
        .first()
    )
    if not active_qr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No active QR code issued")
    png_bytes = render_qr_png_bytes(active_qr)
    return Response(content=png_bytes, media_type="image/png")


@router.post("/my-qr/request-replacement")
def request_qr_replacement(
    payload: QRRevokeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
) -> dict[str, str]:
    if not current_user.student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student profile not found")
    log_audit(
        db,
        actor_user_id=current_user.id,
        action="QR_REPLACEMENT_REQUESTED",
        entity_type="Student",
        entity_id=current_user.student.id,
        reason=payload.reason,
    )
    db.commit()
    return {"message": "QR replacement request submitted to school administration"}


@router.post("/students/{student_id}/generate", response_model=QRMetadataResponse)
def generate_student_qr(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> QRMetadataResponse:
    issue_qr_for_student(db, student_id=student_id, issued_by_user_id=current_user.id)
    db.commit()
    student = db.get(Student, student_id)
    return _student_qr_metadata(db, student)


@router.post("/students/{student_id}/revoke")
def revoke_student_qr(
    student_id: int,
    payload: QRRevokeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> dict[str, int | str]:
    count = revoke_qr_for_student(
        db, student_id=student_id, actor_user_id=current_user.id, reason=payload.reason
    )
    db.commit()
    return {"message": "QR code(s) revoked", "revoked_count": count}


@router.get("/students/{student_id}/image")
def get_student_qr_image(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher_or_admin),
) -> Response:
    if current_user.role == UserRole.TEACHER and current_user.teacher:
        # Verify teacher is assigned to or advises this student's active section
        enr = (
            db.query(Enrollment)
            .filter(Enrollment.student_id == student_id, Enrollment.status == EnrollmentStatus.ACTIVE)
            .first()
        )
        if not enr:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized for this student")
        assigned = (
            db.query(TeacherAssignment)
            .filter(
                TeacherAssignment.teacher_id == current_user.teacher.id,
                TeacherAssignment.section_id == enr.section_id,
            )
            .first()
        )
        is_adviser = enr.section.adviser_teacher_id == current_user.teacher.id
        if not assigned and not is_adviser:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized for this section")

    active_qr = (
        db.query(StudentQRCode)
        .filter(StudentQRCode.student_id == student_id, StudentQRCode.status == QRStatus.ACTIVE)
        .first()
    )
    if not active_qr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No active QR code")
    return Response(content=render_qr_png_bytes(active_qr), media_type="image/png")


@router.get("/students/{student_id}/history", response_model=list[QRHistoryItem])
def get_student_qr_history(
    student_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
) -> list[QRHistoryItem]:
    rows = (
        db.query(StudentQRCode)
        .filter(StudentQRCode.student_id == student_id)
        .order_by(StudentQRCode.issued_at.desc())
        .all()
    )
    return [QRHistoryItem.model_validate(r, from_attributes=True) for r in rows]

