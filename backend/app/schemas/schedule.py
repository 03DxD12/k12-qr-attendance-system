from datetime import date, time
from typing import Optional

from pydantic import BaseModel, Field

from app.models.enums import SchoolShift, SpecialScheduleType


class PolicyCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    grace_period_minutes: int = Field(default=10, ge=0, le=120)
    late_threshold_minutes: int = Field(default=15, ge=0, le=180)
    attendance_cutoff_minutes: int = Field(default=120, ge=15, le=480)
    early_departure_grace_minutes: int = Field(default=10, ge=0, le=120)
    require_time_out: bool = True
    require_classroom_time_out: bool = False
    count_late_as_present: bool = True
    count_excused_as_present: bool = False
    is_default: bool = False


class PolicyItem(PolicyCreate):
    id: int


class ScheduleCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    school_year_id: int
    grade_level_id: Optional[int] = None
    section_id: Optional[int] = None
    subject_id: Optional[int] = None
    policy_id: Optional[int] = None
    school_shift: SchoolShift = SchoolShift.MORNING
    schedule_type: SpecialScheduleType = SpecialScheduleType.REGULAR
    specific_date: Optional[date] = None
    applicable_days: str = Field(default="MON,TUE,WED,THU,FRI", max_length=40)
    start_time: time
    official_arrival_time: time
    grace_period_minutes: int = Field(default=10, ge=0, le=120)
    late_threshold_time: time
    attendance_cutoff_time: time
    scheduled_dismissal_time: time
    time_out_window_start: Optional[time] = None
    time_out_window_end: Optional[time] = None


class ScheduleItem(ScheduleCreate):
    id: int
    is_active: bool

