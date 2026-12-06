from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db, utcnow
from app.core.permissions import get_current_user
from app.models.enums import DeliveryStatus
from app.models.system import Notification
from app.models.user import User

router = APIRouter(prefix="/api/v1/notifications", tags=["Notifications"])


@router.get("/")
def list_my_notifications(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    rows = (
        db.query(Notification)
        .filter(Notification.recipient_user_id == current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(50)
        .all()
    )
    return [
        {
            "id": n.id,
            "title": n.title,
            "message": n.message,
            "delivery_status": n.delivery_status.value,
            "created_at": n.created_at.isoformat(),
            "read_at": n.read_at.isoformat() if n.read_at else None,
        }
        for n in rows
    ]


@router.patch("/{notification_id}/read")
def mark_notification_read(
    notification_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, str]:
    n = db.get(Notification, notification_id)
    if not n or n.recipient_user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")
    n.delivery_status = DeliveryStatus.READ
    n.read_at = utcnow()
    db.commit()
    return {"message": "Marked as read"}

