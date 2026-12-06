from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import get_current_user, require_admin
from app.models.schedule import AttendancePolicy, Schedule
from app.models.user import User
from app.schemas.schedule import PolicyCreate, PolicyItem, ScheduleCreate, ScheduleItem
from app.services.audit_service import log_audit

router = APIRouter(prefix="/api/v1/schedules", tags=["Schedules & Policies"])


@router.get("/policies", response_model=list[PolicyItem])
def list_policies(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[PolicyItem]:
    rows = db.query(AttendancePolicy).order_by(AttendancePolicy.id.asc()).all()
    return [PolicyItem.model_validate(r, from_attributes=True) for r in rows]


@router.post("/policies", response_model=PolicyItem, status_code=status.HTTP_201_CREATED)
def create_policy(
    payload: PolicyCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> PolicyItem:
    if db.query(AttendancePolicy).filter(AttendancePolicy.name == payload.name.strip()).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Policy name already exists")
    if payload.is_default:
        db.query(AttendancePolicy).update({AttendancePolicy.is_default: False})
    p = AttendancePolicy(**payload.model_dump())
    db.add(p)
    db.flush()
    log_audit(
        db,
        actor_user_id=current_user.id,
        action="ATTENDANCE_POLICY_CREATED",
        entity_type="AttendancePolicy",
        entity_id=p.id,
    )
    db.commit()
    db.refresh(p)
    return PolicyItem.model_validate(p, from_attributes=True)


@router.get("/", response_model=list[ScheduleItem])
def list_schedules(
    school_year_id: Optional[int] = Query(default=None),
    section_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[ScheduleItem]:
    q = db.query(Schedule).filter(Schedule.is_active.is_(True))
    if school_year_id:
        q = q.filter(Schedule.school_year_id == school_year_id)
    if section_id:
        q = q.filter(Schedule.section_id == section_id)
    rows = q.order_by(Schedule.id.desc()).all()
    return [ScheduleItem.model_validate(r, from_attributes=True) for r in rows]


@router.post("/", response_model=ScheduleItem, status_code=status.HTTP_201_CREATED)
def create_schedule(
    payload: ScheduleCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> ScheduleItem:
    sched = Schedule(**payload.model_dump(), is_active=True)
    db.add(sched)
    db.flush()
    log_audit(
        db,
        actor_user_id=current_user.id,
        action="SCHEDULE_CREATED",
        entity_type="Schedule",
        entity_id=sched.id,
        new_value={"name": sched.name, "type": sched.schedule_type.value},
    )
    db.commit()
    db.refresh(sched)
    return ScheduleItem.model_validate(sched, from_attributes=True)


@router.delete("/{schedule_id}")
def deactivate_schedule(
    schedule_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> dict[str, str]:
    sched = db.get(Schedule, schedule_id)
    if not sched:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Schedule not found")
    sched.is_active = False
    log_audit(
        db,
        actor_user_id=current_user.id,
        action="SCHEDULE_DEACTIVATED",
        entity_type="Schedule",
        entity_id=sched.id,
    )
    db.commit()
    return {"message": "Schedule deactivated"}

