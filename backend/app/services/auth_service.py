from datetime import timedelta
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import utcnow
from app.core.security import hash_password, verify_password
from app.models.enums import AccountStatus, EnrollmentStatus, UserRole, VerificationStatus
from app.models.school import Enrollment, GradeLevel, SchoolYear, Section
from app.models.user import ParentGuardian, Student, StudentGuardian, Teacher, User
from app.schemas.auth import (
    ParentRegisterRequest,
    StudentRegisterRequest,
    TeacherRegisterRequest,
    UserMeResponse,
)
from app.services.audit_service import log_audit

settings = get_settings()


def build_user_me(user: User) -> UserMeResponse:
    full_name: Optional[str] = None
    is_adviser = False
    student_id: Optional[int] = None
    teacher_id: Optional[int] = None
    parent_id: Optional[int] = None

    if user.student:
        full_name = user.student.full_name
        student_id = user.student.id
    elif user.teacher:
        full_name = user.teacher.full_name
        teacher_id = user.teacher.id
        is_adviser = user.teacher.is_adviser
    elif user.parent_guardian:
        full_name = user.parent_guardian.full_name
        parent_id = user.parent_guardian.id

    return UserMeResponse(
        id=user.id,
        username=user.username,
        email=user.email,
        role=user.role,
        status=user.status,
        full_name=full_name,
        is_adviser=is_adviser,
        student_id=student_id,
        teacher_id=teacher_id,
        parent_id=parent_id,
    )


def authenticate_user(
    db: Session,
    *,
    username_or_email: str,
    password: str,
    ip_address: Optional[str] = None,
) -> User:
    identifier = username_or_email.strip()
    user = (
        db.query(User)
        .filter(or_(User.username == identifier, User.email == identifier.lower()))
        .first()
    )
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )

    now = utcnow()
    if user.locked_until is not None:
        locked_until = user.locked_until
        if locked_until.tzinfo is None:
            locked_until = locked_until.replace(tzinfo=now.tzinfo)
        if locked_until > now:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Account temporarily locked due to repeated failed login attempts. Try again later.",
            )

    if not verify_password(password, user.password_hash):
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= settings.MAX_FAILED_LOGIN_ATTEMPTS:
            user.locked_until = now + timedelta(minutes=settings.LOGIN_LOCKOUT_MINUTES)
        log_audit(
            db,
            actor_user_id=user.id,
            action="LOGIN_FAILED",
            entity_type="User",
            entity_id=user.id,
            ip_address=ip_address,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )

    if user.status != AccountStatus.ACTIVE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Account is {user.status.value.lower()} and cannot sign in",
        )

    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = now
    log_audit(
        db,
        actor_user_id=user.id,
        action="LOGIN_SUCCESS",
        entity_type="User",
        entity_id=user.id,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(user)
    return user


def _check_unique_user(db: Session, username: str, email: str) -> None:
    if db.query(User).filter(User.username == username.strip()).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username is already taken")
    if db.query(User).filter(User.email == email.strip().lower()).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered")


def register_teacher(db: Session, payload: TeacherRegisterRequest) -> User:
    _check_unique_user(db, payload.username, payload.email)
    if db.query(Teacher).filter(Teacher.employee_number == payload.employee_number.strip()).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Employee ID is already registered")

    user = User(
        username=payload.username.strip(),
        email=payload.email.strip().lower(),
        password_hash=hash_password(payload.password),
        role=UserRole.TEACHER,
        status=AccountStatus.PENDING,
    )
    db.add(user)
    db.flush()

    teacher = Teacher(
        user_id=user.id,
        employee_number=payload.employee_number.strip(),
        full_name=payload.full_name.strip(),
        contact_info=payload.contact_info,
    )
    db.add(teacher)
    log_audit(
        db,
        actor_user_id=user.id,
        action="TEACHER_REGISTERED",
        entity_type="User",
        entity_id=user.id,
        new_value={"employee_number": teacher.employee_number, "status": "PENDING"},
    )
    db.commit()
    db.refresh(user)
    return user


def register_student(db: Session, payload: StudentRegisterRequest) -> User:
    _check_unique_user(db, payload.username, payload.email)

    grade = db.get(GradeLevel, payload.grade_level_id)
    section = db.get(Section, payload.section_id)
    school_year = db.get(SchoolYear, payload.school_year_id)
    if not grade or not section or section.grade_level_id != grade.id or not school_year:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid grade level, section, or academic year",
        )

    existing_student = (
        db.query(Student)
        .filter(Student.student_number == payload.student_number.strip())
        .first()
    )
    if existing_student and existing_student.user_id is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account already exists for this student number",
        )

    user = User(
        username=payload.username.strip(),
        email=payload.email.strip().lower(),
        password_hash=hash_password(payload.password),
        role=UserRole.STUDENT,
        status=AccountStatus.PENDING,
    )
    db.add(user)
    db.flush()

    if existing_student:
        existing_student.user_id = user.id
        existing_student.full_name = payload.full_name.strip()
        existing_student.verification_status = VerificationStatus.PENDING
        student = existing_student
    else:
        student = Student(
            user_id=user.id,
            student_number=payload.student_number.strip(),
            full_name=payload.full_name.strip(),
            verification_status=VerificationStatus.PENDING,
        )
        db.add(student)
        db.flush()
        enrollment = Enrollment(
            student_id=student.id,
            section_id=section.id,
            school_year_id=school_year.id,
            status=EnrollmentStatus.ACTIVE,
        )
        db.add(enrollment)

    log_audit(
        db,
        actor_user_id=user.id,
        action="STUDENT_REGISTERED",
        entity_type="Student",
        entity_id=student.id,
        new_value={"student_number": student.student_number, "status": "PENDING"},
    )
    db.commit()
    db.refresh(user)
    return user


def register_parent(db: Session, payload: ParentRegisterRequest) -> User:
    _check_unique_user(db, payload.username, payload.email)

    user = User(
        username=payload.username.strip(),
        email=payload.email.strip().lower(),
        password_hash=hash_password(payload.password),
        role=UserRole.PARENT_GUARDIAN,
        status=AccountStatus.PENDING,
    )
    db.add(user)
    db.flush()

    parent = ParentGuardian(
        user_id=user.id,
        full_name=payload.full_name.strip(),
        contact_info=payload.contact_info,
    )
    db.add(parent)
    db.flush()

    if payload.student_number:
        student = (
            db.query(Student)
            .filter(Student.student_number == payload.student_number.strip())
            .first()
        )
        if not student:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Linked student number not found",
            )
        link = StudentGuardian(
            student_id=student.id,
            guardian_id=parent.id,
            relationship_type=payload.relationship_type.strip(),
            verification_status=VerificationStatus.PENDING,
        )
        db.add(link)

    log_audit(
        db,
        actor_user_id=user.id,
        action="PARENT_REGISTERED",
        entity_type="User",
        entity_id=user.id,
    )
    db.commit()
    db.refresh(user)
    return user

