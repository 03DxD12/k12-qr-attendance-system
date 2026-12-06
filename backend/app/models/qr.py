from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, Enum as SAEnum, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, utcnow
from app.models.enums import QRStatus


class StudentQRCode(Base):
    __tablename__ = "student_qr_codes"
    __table_args__ = (Index("ix_student_qr_active", "student_id", "status"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    qr_token_hash: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    qr_token_encrypted: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    status: Mapped[QRStatus] = mapped_column(
        SAEnum(QRStatus, native_enum=False), nullable=False, default=QRStatus.ACTIVE, index=True
    )
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    revoke_reason: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    replaced_by_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("student_qr_codes.id", ondelete="SET NULL"), nullable=True
    )
    issued_by_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    student: Mapped["Student"] = relationship(back_populates="qr_codes")

