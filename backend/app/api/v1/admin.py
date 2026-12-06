from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import require_admin
from app.core.security import generate_random_token, hash_password, hash_token
from app.models.enums import AccountStatus, DeviceStatus, QRStatus, UserRole, VerificationStatus
from app.models.qr import StudentQRCode
from app.models.system import AuditLog, SystemSetting
from app.models.user import (
    AuthorizedDevice,
    ParentGuardian,
    Student,
    StudentGuardian,
    Teacher,
    User,
)
from app.schemas.admin import (
    AdminCreateUserRequest,
    AuditLogItem,
    DeviceCreateRequest,
    DeviceCreateResponse,
    DeviceListItem,
    ParentLinkItem,
    SettingItem,
    UserListItem,
)
from app.services.audit_service import log_audit
from app.services.qr_service import issue_qr_for_student

router = APIRouter(prefix="/api/v1/admin", tags=["Administration"])


def _user_display_name(user: User) -> Optional[str]:
    if user.student:
        return user.student.full_name
    if user.teacher:
        return user.teacher.full_name
    if user.parent_guardian:
        return user.parent_guardian.full_name
    return user.username


@router.get("/users", response_model=list[UserListItem])
def list_users(
    role: Optional[UserRole] = Query(default=None),
    account_status: Optional[AccountStatus] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
) -> list[UserListItem]:
    q = db.query(User)
    if role:
        q = q.filter(User.role == role)
    if account_status:
        q = q.filter(User.status == account_status)
    users = q.order_by(User.created_at.desc()).all()
    return [
        UserListItem(
            id=u.id,
            username=u.username,
            email=u.email,
            role=u.role,
            status=u.status,
            full_name=_user_display_name(u),
            created_at=u.created_at,
        )
        for u in users
    ]


@router.post("/users", response_model=UserListItem, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: AdminCreateUserRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> UserListItem:
    if payload.role == UserRole.SUPER_ADMIN and current_user.role != UserRole.SUPER_ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only a Super Administrator can create another Super Administrator",
        )
    if db.query(User).filter(User.username == payload.username.strip()).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username already exists")
    if db.query(User).filter(User.email == payload.email.strip().lower()).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already exists")

    user = User(
        username=payload.username.strip(),
        email=payload.email.strip().lower(),
        password_hash=hash_password(payload.password),
        role=payload.role,
        status=AccountStatus.ACTIVE,
    )
    db.add(user)
    db.flush()

    if payload.role == UserRole.TEACHER:
        emp_no = payload.employee_number or f"EMP-{user.id:05d}"
        db.add(
            Teacher(
                user_id=user.id,
                employee_number=emp_no,
                full_name=payload.full_name.strip(),
                contact_info=payload.contact_info,
                is_adviser=payload.is_adviser,
            )
        )
    elif payload.role == UserRole.STUDENT:
        stud_no = payload.student_number or f"STU-{user.id:05d}"
        db.add(
            Student(
                user_id=user.id,
                student_number=stud_no,
                full_name=payload.full_name.strip(),
                contact_info=payload.contact_info,
                verification_status=VerificationStatus.VERIFIED,
            )
        )
    elif payload.role == UserRole.PARENT_GUARDIAN:
        db.add(
            ParentGuardian(
                user_id=user.id,
                full_name=payload.full_name.strip(),
                contact_info=payload.contact_info,
            )
        )

    log_audit(
        db,
        actor_user_id=current_user.id,
        action="ADMIN_CREATED_USER",
        entity_type="User",
        entity_id=user.id,
        new_value={"username": user.username, "role": user.role.value},
    )
    db.commit()
    db.refresh(user)
    return UserListItem(
        id=user.id,
        username=user.username,
        email=user.email,
        role=user.role,
        status=user.status,
        full_name=_user_display_name(user),
        created_at=user.created_at,
    )


def _transition_user_status(
    db: Session,
    user_id: int,
    target_status: AccountStatus,
    actor: User,
    action: str,
) -> UserListItem:
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if user.id == actor.id and target_status == AccountStatus.SUSPENDED:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot suspend your own account")

    old_status = user.status.value
    user.status = target_status
    if target_status == AccountStatus.ACTIVE and user.student:
        user.student.verification_status = VerificationStatus.VERIFIED
        has_qr = (
            db.query(StudentQRCode)
            .filter(
                StudentQRCode.student_id == user.student.id,
                StudentQRCode.status == QRStatus.ACTIVE,
            )
            .first()
        )
        if not has_qr:
            issue_qr_for_student(
                db,
                student_id=user.student.id,
                issued_by_user_id=actor.id,
                reason="Initial QR issued on student verification",
            )
    elif target_status == AccountStatus.REJECTED and user.student:
        user.student.verification_status = VerificationStatus.REJECTED

    log_audit(
        db,
        actor_user_id=actor.id,
        action=action,
        entity_type="User",
        entity_id=user.id,
        old_value={"status": old_status},
        new_value={"status": target_status.value},
    )
    db.commit()
    db.refresh(user)
    return UserListItem(
        id=user.id,
        username=user.username,
        email=user.email,
        role=user.role,
        status=user.status,
        full_name=_user_display_name(user),
        created_at=user.created_at,
    )


@router.post("/users/{user_id}/approve", response_model=UserListItem)
def approve_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> UserListItem:
    return _transition_user_status(db, user_id, AccountStatus.ACTIVE, current_user, "USER_APPROVED")


@router.post("/users/{user_id}/reject", response_model=UserListItem)
def reject_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> UserListItem:
    return _transition_user_status(db, user_id, AccountStatus.REJECTED, current_user, "USER_REJECTED")


@router.post("/users/{user_id}/suspend", response_model=UserListItem)
def suspend_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> UserListItem:
    return _transition_user_status(db, user_id, AccountStatus.SUSPENDED, current_user, "USER_SUSPENDED")


@router.post("/users/{user_id}/reactivate", response_model=UserListItem)
def reactivate_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> UserListItem:
    return _transition_user_status(db, user_id, AccountStatus.ACTIVE, current_user, "USER_REACTIVATED")


@router.get("/audit-logs", response_model=list[AuditLogItem])
def list_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
) -> list[AuditLogItem]:
    rows = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit).all()
    return [AuditLogItem.model_validate(r, from_attributes=True) for r in rows]


@router.get("/devices", response_model=list[DeviceListItem])
def list_devices(
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
) -> list[DeviceListItem]:
    rows = db.query(AuthorizedDevice).order_by(AuthorizedDevice.created_at.desc()).all()
    return [DeviceListItem.model_validate(r, from_attributes=True) for r in rows]


@router.post("/devices", response_model=DeviceCreateResponse, status_code=status.HTTP_201_CREATED)
def register_device(
    payload: DeviceCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> DeviceCreateResponse:
    if db.query(AuthorizedDevice).filter(AuthorizedDevice.device_name == payload.device_name.strip()).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Device name already registered")

    raw_token = generate_random_token(24)
    device = AuthorizedDevice(
        device_name=payload.device_name.strip(),
        device_type=payload.device_type.strip(),
        device_token_hash=hash_token(raw_token),
        status=DeviceStatus.ACTIVE,
        registered_by_user_id=current_user.id,
    )
    db.add(device)
    db.flush()
    log_audit(
        db,
        actor_user_id=current_user.id,
        action="DEVICE_REGISTERED",
        entity_type="AuthorizedDevice",
        entity_id=device.id,
        new_value={"device_name": device.device_name},
    )
    db.commit()
    db.refresh(device)
    return DeviceCreateResponse(
        id=device.id,
        device_name=device.device_name,
        device_type=device.device_type,
        status=device.status,
        device_token=raw_token,
    )


@router.post("/devices/{device_id}/revoke", response_model=DeviceListItem)
def revoke_device(
    device_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> DeviceListItem:
    device = db.get(AuthorizedDevice, device_id)
    if not device:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Device not found")
    device.status = DeviceStatus.REVOKED
    log_audit(
        db,
        actor_user_id=current_user.id,
        action="DEVICE_REVOKED",
        entity_type="AuthorizedDevice",
        entity_id=device.id,
    )
    db.commit()
    db.refresh(device)
    return DeviceListItem.model_validate(device, from_attributes=True)


@router.get("/parent-links", response_model=list[ParentLinkItem])
def list_parent_links(
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
) -> list[ParentLinkItem]:
    links = db.query(StudentGuardian).order_by(StudentGuardian.created_at.desc()).all()
    return [
        ParentLinkItem(
            id=link.id,
            student_id=link.student_id,
            student_number=link.student.student_number,
            student_name=link.student.full_name,
            guardian_id=link.guardian_id,
            guardian_name=link.guardian.full_name,
            relationship_type=link.relationship_type,
            verification_status=link.verification_status,
        )
        for link in links
    ]


@router.post("/parent-links/{link_id}/verify", response_model=ParentLinkItem)
def verify_parent_link(
    link_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> ParentLinkItem:
    link = db.get(StudentGuardian, link_id)
    if not link:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Parent-student link not found")
    link.verification_status = VerificationStatus.VERIFIED
    link.verified_by_user_id = current_user.id
    if link.guardian.user.status == AccountStatus.PENDING:
        link.guardian.user.status = AccountStatus.ACTIVE
    log_audit(
        db,
        actor_user_id=current_user.id,
        action="PARENT_LINK_VERIFIED",
        entity_type="StudentGuardian",
        entity_id=link.id,
    )
    db.commit()
    db.refresh(link)
    return ParentLinkItem(
        id=link.id,
        student_id=link.student_id,
        student_number=link.student.student_number,
        student_name=link.student.full_name,
        guardian_id=link.guardian_id,
        guardian_name=link.guardian.full_name,
        relationship_type=link.relationship_type,
        verification_status=link.verification_status,
    )


@router.get("/settings", response_model=list[SettingItem])
def get_settings_list(
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
) -> list[SettingItem]:
    rows = db.query(SystemSetting).order_by(SystemSetting.setting_key.asc()).all()
    return [SettingItem(setting_key=r.setting_key, setting_value=r.setting_value) for r in rows]


@router.put("/settings", response_model=SettingItem)
def upsert_setting(
    payload: SettingItem,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> SettingItem:
    row = db.query(SystemSetting).filter(SystemSetting.setting_key == payload.setting_key).first()
    old_val = row.setting_value if row else None
    if row:
        row.setting_value = payload.setting_value
    else:
        row = SystemSetting(setting_key=payload.setting_key, setting_value=payload.setting_value)
        db.add(row)
    log_audit(
        db,
        actor_user_id=current_user.id,
        action="SYSTEM_SETTING_UPDATED",
        entity_type="SystemSetting",
        entity_id=payload.setting_key,
        old_value={"value": old_val},
        new_value={"value": payload.setting_value},
    )
    db.commit()
    return SettingItem(setting_key=row.setting_key, setting_value=row.setting_value)
