import io
from typing import Optional

import qrcode
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import utcnow
from app.core.security import decrypt_qr_token, encrypt_qr_token, generate_random_token, hash_token
from app.models.enums import AccountStatus, QRStatus, VerificationStatus
from app.models.qr import StudentQRCode
from app.models.user import Student
from app.services.audit_service import log_audit


def extract_qr_token(raw_payload: str) -> str:
    cleaned = raw_payload.strip()
    if "/q/" in cleaned:
        return cleaned.rsplit("/q/", 1)[-1].strip()
    return cleaned


def build_qr_payload(raw_token: str) -> str:
    return f"https://attend.school.local/q/{raw_token}"


def issue_qr_for_student(
    db: Session,
    *,
    student_id: int,
    issued_by_user_id: Optional[int],
    reason: Optional[str] = None,
) -> tuple[StudentQRCode, str]:
    student = db.get(Student, student_id)
    if not student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found")
    if student.verification_status != VerificationStatus.VERIFIED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Student must be verified before issuing a QR code",
        )

    raw_token = generate_random_token(32)
    token_hash = hash_token(raw_token)
    encrypted = encrypt_qr_token(raw_token)

    new_qr = StudentQRCode(
        student_id=student.id,
        qr_token_hash=token_hash,
        qr_token_encrypted=encrypted,
        status=QRStatus.ACTIVE,
        issued_by_user_id=issued_by_user_id,
    )
    db.add(new_qr)
    db.flush()

    old_active = (
        db.query(StudentQRCode)
        .filter(
            StudentQRCode.student_id == student.id,
            StudentQRCode.status == QRStatus.ACTIVE,
            StudentQRCode.id != new_qr.id,
        )
        .all()
    )
    now = utcnow()
    for old in old_active:
        old.status = QRStatus.REPLACED
        old.revoked_at = now
        old.revoke_reason = reason or "Replaced by new QR code"
        old.replaced_by_id = new_qr.id

    log_audit(
        db,
        actor_user_id=issued_by_user_id,
        action="QR_ISSUED",
        entity_type="StudentQRCode",
        entity_id=new_qr.id,
        new_value={"student_id": student.id, "replaced_count": len(old_active)},
        reason=reason,
    )
    return new_qr, raw_token


def revoke_qr_for_student(
    db: Session,
    *,
    student_id: int,
    actor_user_id: int,
    reason: str,
) -> int:
    active_qrs = (
        db.query(StudentQRCode)
        .filter(StudentQRCode.student_id == student_id, StudentQRCode.status == QRStatus.ACTIVE)
        .all()
    )
    now = utcnow()
    for qr in active_qrs:
        qr.status = QRStatus.REVOKED
        qr.revoked_at = now
        qr.revoke_reason = reason
    if active_qrs:
        log_audit(
            db,
            actor_user_id=actor_user_id,
            action="QR_REVOKED",
            entity_type="Student",
            entity_id=student_id,
            reason=reason,
        )
    return len(active_qrs)


def resolve_qr_student(db: Session, raw_payload: str) -> Student:
    token = extract_qr_token(raw_payload)
    if not token or len(token) < 16:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid QR code format")

    token_hash = hash_token(token)
    qr = db.query(StudentQRCode).filter(StudentQRCode.qr_token_hash == token_hash).first()
    if not qr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unrecognized QR code")
    if qr.status != QRStatus.ACTIVE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"QR code has been {qr.status.value.lower()}",
        )

    student = qr.student
    if student.verification_status != VerificationStatus.VERIFIED:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Student account is not verified",
        )
    if student.user and student.user.status != AccountStatus.ACTIVE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Student account is {student.user.status.value.lower()}",
        )
    return student


def render_qr_png_bytes(qr_record: StudentQRCode) -> bytes:
    if not qr_record.qr_token_encrypted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="QR token cannot be rendered; please regenerate",
        )
    raw_token = decrypt_qr_token(qr_record.qr_token_encrypted)
    if not raw_token:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="QR decryption failed")

    payload = build_qr_payload(raw_token)
    img = qrcode.make(payload)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()

