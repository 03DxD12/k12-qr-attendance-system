from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field

from app.models.enums import AccountStatus, DeviceStatus, UserRole, VerificationStatus


class AdminCreateUserRequest(BaseModel):
    username: str = Field(min_length=3, max_length=80)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    role: UserRole
    full_name: str = Field(min_length=2, max_length=200)
    employee_number: Optional[str] = Field(default=None, max_length=50)
    student_number: Optional[str] = Field(default=None, max_length=50)
    contact_info: Optional[str] = Field(default=None, max_length=120)
    is_adviser: bool = False


class UserListItem(BaseModel):
    id: int
    username: str
    email: str
    role: UserRole
    status: AccountStatus
    full_name: Optional[str] = None
    created_at: datetime


class DeviceCreateRequest(BaseModel):
    device_name: str = Field(min_length=2, max_length=120)
    device_type: str = Field(default="GATE_SCANNER", max_length=60)


class DeviceCreateResponse(BaseModel):
    id: int
    device_name: str
    device_type: str
    status: DeviceStatus
    device_token: str


class DeviceListItem(BaseModel):
    id: int
    device_name: str
    device_type: str
    status: DeviceStatus
    last_seen_at: Optional[datetime]
    created_at: datetime


class AuditLogItem(BaseModel):
    id: int
    actor_user_id: Optional[int]
    action: str
    entity_type: str
    entity_id: Optional[str]
    old_value_json: Optional[str]
    new_value_json: Optional[str]
    reason: Optional[str]
    ip_address: Optional[str]
    created_at: datetime


class ParentLinkItem(BaseModel):
    id: int
    student_id: int
    student_number: str
    student_name: str
    guardian_id: int
    guardian_name: str
    relationship_type: str
    verification_status: VerificationStatus


class SettingItem(BaseModel):
    setting_key: str
    setting_value: str

