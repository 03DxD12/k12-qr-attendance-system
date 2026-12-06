from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import require_roles
from app.models.attendance import ClassroomAttendanceRecord, DailyAttendanceSummary
from app.models.enums import EnrollmentStatus, UserRole, VerificationStatus
from app.models.school import Enrollment
from app.models.user import Student, StudentGuardian, User

router = APIRouter(prefix="/api/v1/parent", tags=["Parent / Guardian"])


class LinkStudentRequest(BaseModel):
    student_number: str = Field(min_length=2, max_length=50)
    relationship_type: str = Field(default="Parent/Guardian", max_length=60)


@router.get("/children")
def list_linked_children(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.PARENT_GUARDIAN)),
) -> list[dict]:
    if not current_user.parent_guardian:
        return []
    links = (
        db.query(StudentGuardian)
        .filter(StudentGuardian.guardian_id == current_user.parent_guardian.id)
        .all()
    )
    items = []
    for link in links:
        if link.verification_status != VerificationStatus.VERIFIED:
            items.append(
                {
                    "student_id": link.student_id,
                    "student_number": link.student.student_number,
                    "full_name": link.student.full_name,
                    "relationship_type": link.relationship_type,
                    "verification_status": link.verification_status.value,
                }
            )
            continue
        enr = (
            db.query(Enrollment)
            .filter(
                Enrollment.student_id == link.student_id,
                Enrollment.status == EnrollmentStatus.ACTIVE,
            )
            .first()
        )
        items.append(
            {
                "student_id": link.student_id,
                "student_number": link.student.student_number,
                "full_name": link.student.full_name,
                "grade_level": enr.section.grade_level.grade_name if enr else None,
                "section": enr.section.section_name if enr else None,
                "relationship_type": link.relationship_type,
                "verification_status": link.verification_status.value,
            }
        )
    return items


@router.post("/link-student", status_code=status.HTTP_201_CREATED)
def request_link_student(
    payload: LinkStudentRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.PARENT_GUARDIAN)),
) -> dict[str, str]:
    if not current_user.parent_guardian:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Parent profile not found")
    student = (
        db.query(Student).filter(Student.student_number == payload.student_number.strip()).first()
    )
    if not student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found")

    existing = (
        db.query(StudentGuardian)
        .filter(
            StudentGuardian.student_id == student.id,
            StudentGuardian.guardian_id == current_user.parent_guardian.id,
        )
        .first()
    )
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Link already requested")

    db.add(
        StudentGuardian(
            student_id=student.id,
            guardian_id=current_user.parent_guardian.id,
            relationship_type=payload.relationship_type.strip(),
            verification_status=VerificationStatus.PENDING,
        )
    )
    db.commit()
    return {"message": "Link request submitted and pending administrator verification"}


@router.get("/children/{student_id}/attendance")
def get_child_attendance(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.PARENT_GUARDIAN)),
) -> dict:
    if not current_user.parent_guardian:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
    link = (
        db.query(StudentGuardian)
        .filter(
            StudentGuardian.student_id == student_id,
            StudentGuardian.guardian_id == current_user.parent_guardian.id,
            StudentGuardian.verification_status == VerificationStatus.VERIFIED,
        )
        .first()
    )
    if not link:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Parent-child relationship is not verified",
        )

    daily = (
        db.query(DailyAttendanceSummary)
        .filter(DailyAttendanceSummary.student_id == student_id)
        .order_by(DailyAttendanceSummary.attendance_date.desc())
        .limit(30)
        .all()
    )
    classroom = (
        db.query(ClassroomAttendanceRecord)
        .filter(ClassroomAttendanceRecord.student_id == student_id)
        .order_by(ClassroomAttendanceRecord.updated_at.desc())
        .limit(30)
        .all()
    )
    return {
        "student_name": link.student.full_name,
        "daily_history": [
            {
                "date": d.attendance_date.isoformat(),
                "status": d.calculated_status.value,
                "time_in": d.first_time_in.isoformat() if d.first_time_in else None,
                "time_out": d.last_time_out.isoformat() if d.last_time_out else None,
            }
            for d in daily
        ],
        "classroom_history": [
            {
                "date": c.session.attendance_date.isoformat(),
                "subject_name": c.session.subject.subject_name,
                "status": c.status.value,
            }
            for c in classroom
        ],
    }

