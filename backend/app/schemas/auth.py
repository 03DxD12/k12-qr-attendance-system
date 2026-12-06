from typing import Optional

from pydantic import BaseModel, EmailStr, Field

from app.models.enums import AccountStatus, UserRole


class LoginRequest(BaseModel):
    username_or_email: str = Field(min_length=2, max_length=255)
    password: str = Field(min_length=6, max_length=128)


class UserMeResponse(BaseModel):
    id: int
    username: str
    email: str
    role: UserRole
    status: AccountStatus
    full_name: Optional[str] = None
    is_adviser: bool = False
    student_id: Optional[int] = None
    teacher_id: Optional[int] = None
    parent_id: Optional[int] = None


class LoginResponse(BaseModel):
    user: UserMeResponse
    access_token: str
    token_type: str = "bearer"


class TeacherRegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=200)
    employee_number: str = Field(min_length=2, max_length=50)
    email: EmailStr
    username: str = Field(min_length=3, max_length=80)
    contact_info: Optional[str] = Field(default=None, max_length=120)
    password: str = Field(min_length=8, max_length=128)


class StudentRegisterRequest(BaseModel):
    student_number: str = Field(min_length=2, max_length=50)
    full_name: str = Field(min_length=2, max_length=200)
    grade_level_id: int
    section_id: int
    school_year_id: int
    email: EmailStr
    username: str = Field(min_length=3, max_length=80)
    password: str = Field(min_length=8, max_length=128)


class ParentRegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=200)
    email: EmailStr
    username: str = Field(min_length=3, max_length=80)
    contact_info: Optional[str] = Field(default=None, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    student_number: Optional[str] = Field(default=None, max_length=50)
    relationship_type: str = Field(default="Parent/Guardian", max_length=60)


class RegistrationResponse(BaseModel):
    message: str
    user_id: int
    status: AccountStatus

