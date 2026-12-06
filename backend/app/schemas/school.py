from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, Field

from app.models.enums import EnrollmentStatus, VerificationStatus


class SchoolYearCreate(BaseModel):
    year_name: str = Field(min_length=4, max_length=40)
    start_date: date
    end_date: date
    is_active: bool = False


class SchoolYearItem(BaseModel):
    id: int
    year_name: str
    start_date: date
    end_date: date
    is_active: bool


class GradeLevelCreate(BaseModel):
    grade_name: str = Field(min_length=2, max_length=40)
    level_order: int = Field(ge=1, le=12)


class GradeLevelItem(BaseModel):
    id: int
    grade_name: str
    level_order: int


class SectionCreate(BaseModel):
    grade_level_id: int
    section_name: str = Field(min_length=1, max_length=80)
    adviser_teacher_id: Optional[int] = None


class SectionItem(BaseModel):
    id: int
    grade_level_id: int
    grade_name: str
    section_name: str
    adviser_teacher_id: Optional[int] = None
    adviser_name: Optional[str] = None


class SubjectCreate(BaseModel):
    subject_code: str = Field(min_length=2, max_length=40)
    subject_name: str = Field(min_length=2, max_length=120)
    grade_level_id: Optional[int] = None


class SubjectItem(BaseModel):
    id: int
    subject_code: str
    subject_name: str
    grade_level_id: Optional[int] = None


class EnrollmentCreate(BaseModel):
    student_id: Optional[int] = None
    student_number: Optional[str] = None
    full_name: Optional[str] = None
    section_id: int
    school_year_id: int


class EnrollmentItem(BaseModel):
    id: int
    student_id: int
    student_number: str
    student_name: str
    section_id: int
    section_name: str
    grade_name: str
    school_year_id: int
    school_year_name: str
    status: EnrollmentStatus
    enrolled_at: datetime


class TeacherAssignmentCreate(BaseModel):
    teacher_id: int
    section_id: int
    subject_id: int
    school_year_id: int


class TeacherAssignmentItem(BaseModel):
    id: int
    teacher_id: int
    teacher_name: str
    section_id: int
    section_name: str
    grade_name: str
    subject_id: int
    subject_code: str
    subject_name: str
    school_year_id: int
    school_year_name: str


class StudentItem(BaseModel):
    id: int
    student_number: str
    full_name: str
    verification_status: VerificationStatus
    grade_level: Optional[str] = None
    section_name: Optional[str] = None
    section_id: Optional[int] = None
    has_photo: bool = False


class TeacherListItem(BaseModel):
    id: int
    user_id: int
    employee_number: str
    full_name: str
    is_adviser: bool

