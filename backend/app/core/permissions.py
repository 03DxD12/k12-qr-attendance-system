from typing import Optional

from fastapi import Depends, Header, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db, utcnow
from app.core.security import decode_access_token, hash_token
from app.models.enums import AccountStatus, DeviceStatus, UserRole
from app.models.user import AuthorizedDevice, User

ACCESS_COOKIE_NAME = "access_token"


def _extract_token(request: Request, authorization: Optional[str] = None) -> Optional[str]:
    cookie_token = request.cookies.get(ACCESS_COOKIE_NAME)
    if cookie_token:
        return cookie_token
    if authorization and authorization.lower().startswith("bearer "):
        return authorization.split(" ", 1)[1].strip()
    return None


def get_current_user(
    request: Request,
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    token = _extract_token(request, authorization)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )

    payload = decode_access_token(token)
    if not payload or "sub" not in payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session",
        )

    user = db.get(User, int(payload["sub"]))
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")

    if user.status != AccountStatus.ACTIVE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Account is {user.status.value.lower()}",
        )

    return user


def require_roles(*allowed_roles: UserRole):
    def _dependency(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions for this operation",
            )
        return current_user

    return _dependency


require_admin = require_roles(UserRole.SUPER_ADMIN, UserRole.SCHOOL_ADMIN)
require_super_admin = require_roles(UserRole.SUPER_ADMIN)
require_teacher_or_admin = require_roles(
    UserRole.SUPER_ADMIN, UserRole.SCHOOL_ADMIN, UserRole.TEACHER
)
require_gate_personnel = require_roles(
    UserRole.SUPER_ADMIN, UserRole.SCHOOL_ADMIN, UserRole.ATTENDANCE_PERSONNEL
)


def get_optional_authorized_device(
    x_device_token: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> Optional[AuthorizedDevice]:
    if not x_device_token:
        return None
    token_hash = hash_token(x_device_token)
    device = (
        db.query(AuthorizedDevice)
        .filter(AuthorizedDevice.device_token_hash == token_hash)
        .first()
    )
    if not device or device.status != DeviceStatus.ACTIVE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Unauthorized or revoked scanner device",
        )
    device.last_seen_at = utcnow()
    db.flush()
    return device

