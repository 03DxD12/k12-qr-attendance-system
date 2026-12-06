import csv
import io
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db, utcnow
from app.core.permissions import get_current_user, require_admin, require_teacher_or_admin
from app.models.enums import AccountStatus, EnrollmentStatus, QRStatus, UserRole, VerificationStatus
from app.models.qr import StudentQRCode
from app.models.school import (
    Enrollment,
    GradeLevel,
    SchoolYear,
    Section,
    Subject,
    TeacherAssignment,
)
from app.models.user import Student, StudentGuardian, Teacher, User
from app.schemas.school import (
    EnrollmentCreate,
    EnrollmentItem,
    GradeLevelCreate,
    GradeLevelItem,
    SchoolYearCreate,
    SchoolYearItem,
    SectionCreate,
    SectionItem,
    StudentItem,
    SubjectCreate,
    SubjectItem,
    TeacherAssignmentCreate,
    TeacherAssignmentItem,
    TeacherListItem,
)
from app.services.audit_service import log_audit
from app.services.qr_service import issue_qr_for_student

router = APIRouter(prefix="/api/v1/school", tags=["School Management"])
settings = get_settings()


@router.get("/catalog")
def get_public_catalog(db: Session = Depends(get_db)) -> dict:
    years = db.query(SchoolYear).order_by(SchoolYear.start_date.desc()).all()
    grades = db.query(GradeLevel).order_by(GradeLevel.level_order.asc()).all()
    sections = db.query(Section).order_by(Section.grade_level_id.asc(), Section.section_name.asc()).all()
    return {
        "school_years": [
            {"id": y.id, "year_name": y.year_name, "is_active": y.is_active} for y in years
        ],
        "grade_levels": [
            {"id": g.id, "grade_name": g.grade_name, "level_order": g.level_order} for g in grades
        ],
        "sections": [
            {
                "id": s.id,
                "grade_level_id": s.grade_level_id,
                "section_name": s.section_name,
            }
            for s in sections
        ],
    }


@router.get("/academic-years", response_model=list[SchoolYearItem])
def list_academic_years(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[SchoolYearItem]:
    rows = db.query(SchoolYear).order_by(SchoolYear.start_date.desc()).all()
    return [SchoolYearItem.model_validate(r, from_attributes=True) for r in rows]


@router.post("/academic-years", response_model=SchoolYearItem, status_code=status.HTTP_201_CREATED)
def create_academic_year(
    payload: SchoolYearCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> SchoolYearItem:
    if db.query(SchoolYear).filter(SchoolYear.year_name == payload.year_name.strip()).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Academic year already exists")
    if payload.is_active:
        db.query(SchoolYear).update({SchoolYear.is_active: False})
    sy = SchoolYear(
        year_name=payload.year_name.strip(),
        start_date=payload.start_date,
        end_date=payload.end_date,
        is_active=payload.is_active,
    )
    db.add(sy)
    db.flush()
    log_audit(
        db,
        actor_user_id=current_user.id,
        action="SCHOOL_YEAR_CREATED",
        entity_type="SchoolYear",
        entity_id=sy.id,
        new_value={"year_name": sy.year_name},
    )
    db.commit()
    db.refresh(sy)
    return SchoolYearItem.model_validate(sy, from_attributes=True)


@router.post("/academic-years/{year_id}/activate", response_model=SchoolYearItem)
def activate_academic_year(
    year_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> SchoolYearItem:
    sy = db.get(SchoolYear, year_id)
    if not sy:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Academic year not found")
    db.query(SchoolYear).update({SchoolYear.is_active: False})
    sy.is_active = True
    log_audit(
        db,
        actor_user_id=current_user.id,
        action="SCHOOL_YEAR_ACTIVATED",
        entity_type="SchoolYear",
        entity_id=sy.id,
    )
    db.commit()
    db.refresh(sy)
    return SchoolYearItem.model_validate(sy, from_attributes=True)


@router.get("/grade-levels", response_model=list[GradeLevelItem])
def list_grade_levels(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[GradeLevelItem]:
    rows = db.query(GradeLevel).order_by(GradeLevel.level_order.asc()).all()
    return [GradeLevelItem.model_validate(r, from_attributes=True) for r in rows]


@router.post("/grade-levels", response_model=GradeLevelItem, status_code=status.HTTP_201_CREATED)
def create_grade_level(
    payload: GradeLevelCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> GradeLevelItem:
    gl = GradeLevel(grade_name=payload.grade_name.strip(), level_order=payload.level_order)
    db.add(gl)
    db.flush()
    log_audit(
        db,
        actor_user_id=current_user.id,
        action="GRADE_LEVEL_CREATED",
        entity_type="GradeLevel",
        entity_id=gl.id,
    )
    db.commit()
    db.refresh(gl)
    return GradeLevelItem.model_validate(gl, from_attributes=True)


@router.get("/sections", response_model=list[SectionItem])
def list_sections(
    grade_level_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[SectionItem]:
    q = db.query(Section)
    if grade_level_id:
        q = q.filter(Section.grade_level_id == grade_level_id)
    rows = q.order_by(Section.grade_level_id.asc(), Section.section_name.asc()).all()
    return [
        SectionItem(
            id=s.id,
            grade_level_id=s.grade_level_id,
            grade_name=s.grade_level.grade_name,
            section_name=s.section_name,
            adviser_teacher_id=s.adviser_teacher_id,
            adviser_name=s.adviser.full_name if s.adviser else None,
        )
        for s in rows
    ]


@router.post("/sections", response_model=SectionItem, status_code=status.HTTP_201_CREATED)
def create_section(
    payload: SectionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> SectionItem:
    if not db.get(GradeLevel, payload.grade_level_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grade level not found")
    if payload.adviser_teacher_id:
        teacher = db.get(Teacher, payload.adviser_teacher_id)
        if not teacher:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Adviser teacher not found")
        teacher.is_adviser = True
    sec = Section(
        grade_level_id=payload.grade_level_id,
        section_name=payload.section_name.strip(),
        adviser_teacher_id=payload.adviser_teacher_id,
    )
    db.add(sec)
    db.flush()
    log_audit(
        db,
        actor_user_id=current_user.id,
        action="SECTION_CREATED",
        entity_type="Section",
        entity_id=sec.id,
    )
    db.commit()
    db.refresh(sec)
    return SectionItem(
        id=sec.id,
        grade_level_id=sec.grade_level_id,
        grade_name=sec.grade_level.grade_name,
        section_name=sec.section_name,
        adviser_teacher_id=sec.adviser_teacher_id,
        adviser_name=sec.adviser.full_name if sec.adviser else None,
    )


@router.patch("/sections/{section_id}/adviser", response_model=SectionItem)
def assign_section_adviser(
    section_id: int,
    teacher_id: int = Query(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> SectionItem:
    sec = db.get(Section, section_id)
    teacher = db.get(Teacher, teacher_id)
    if not sec or not teacher:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Section or teacher not found")
    sec.adviser_teacher_id = teacher.id
    teacher.is_adviser = True
    log_audit(
        db,
        actor_user_id=current_user.id,
        action="ADVISER_ASSIGNED",
        entity_type="Section",
        entity_id=sec.id,
        new_value={"adviser_teacher_id": teacher.id},
    )
    db.commit()
    db.refresh(sec)
    return SectionItem(
        id=sec.id,
        grade_level_id=sec.grade_level_id,
        grade_name=sec.grade_level.grade_name,
        section_name=sec.section_name,
        adviser_teacher_id=sec.adviser_teacher_id,
        adviser_name=teacher.full_name,
    )


@router.get("/subjects", response_model=list[SubjectItem])
def list_subjects(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[SubjectItem]:
    rows = db.query(Subject).order_by(Subject.subject_code.asc()).all()
    return [SubjectItem.model_validate(r, from_attributes=True) for r in rows]


@router.post("/subjects", response_model=SubjectItem, status_code=status.HTTP_201_CREATED)
def create_subject(
    payload: SubjectCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> SubjectItem:
    if db.query(Subject).filter(Subject.subject_code == payload.subject_code.strip().upper()).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Subject code already exists")
    subj = Subject(
        subject_code=payload.subject_code.strip().upper(),
        subject_name=payload.subject_name.strip(),
        grade_level_id=payload.grade_level_id,
    )
    db.add(subj)
    db.flush()
    log_audit(
        db,
        actor_user_id=current_user.id,
        action="SUBJECT_CREATED",
        entity_type="Subject",
        entity_id=subj.id,
    )
    db.commit()
    db.refresh(subj)
    return SubjectItem.model_validate(subj, from_attributes=True)


@router.get("/teachers", response_model=list[TeacherListItem])
def list_teachers(
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
) -> list[TeacherListItem]:
    rows = db.query(Teacher).order_by(Teacher.full_name.asc()).all()
    return [TeacherListItem.model_validate(r, from_attributes=True) for r in rows]


@router.get("/enrollments", response_model=list[EnrollmentItem])
def list_enrollments(
    section_id: Optional[int] = Query(default=None),
    school_year_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher_or_admin),
) -> list[EnrollmentItem]:
    q = db.query(Enrollment)
    if section_id:
        q = q.filter(Enrollment.section_id == section_id)
    if school_year_id:
        q = q.filter(Enrollment.school_year_id == school_year_id)
    if current_user.role == UserRole.TEACHER and current_user.teacher:
        assigned_sec_ids = [
            a.section_id
            for a in db.query(TeacherAssignment).filter(
                TeacherAssignment.teacher_id == current_user.teacher.id
            )
        ]
        advised_sec_ids = [
            s.id
            for s in db.query(Section).filter(Section.adviser_teacher_id == current_user.teacher.id)
        ]
        allowed_ids = set(assigned_sec_ids + advised_sec_ids)
        if not allowed_ids:
            return []
        q = q.filter(Enrollment.section_id.in_(allowed_ids))

    rows = q.order_by(Enrollment.enrolled_at.desc()).all()
    return [
        EnrollmentItem(
            id=e.id,
            student_id=e.student_id,
            student_number=e.student.student_number,
            student_name=e.student.full_name,
            section_id=e.section_id,
            section_name=e.section.section_name,
            grade_name=e.section.grade_level.grade_name,
            school_year_id=e.school_year_id,
            school_year_name=e.school_year.year_name,
            status=e.status,
            enrolled_at=e.enrolled_at,
        )
        for e in rows
    ]


@router.post("/enrollments", response_model=EnrollmentItem, status_code=status.HTTP_201_CREATED)
def create_or_transfer_enrollment(
    payload: EnrollmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> EnrollmentItem:
    section = db.get(Section, payload.section_id)
    sy = db.get(SchoolYear, payload.school_year_id)
    if not section or not sy:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Section or school year not found")

    student: Optional[Student] = None
    if payload.student_id:
        student = db.get(Student, payload.student_id)
    elif payload.student_number:
        student = (
            db.query(Student).filter(Student.student_number == payload.student_number.strip()).first()
        )
        if not student and payload.full_name:
            student = Student(
                student_number=payload.student_number.strip(),
                full_name=payload.full_name.strip(),
                verification_status=VerificationStatus.VERIFIED,
            )
            db.add(student)
            db.flush()

    if not student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found")

    # Preserve previous active enrollment history when transferring
    prev_active = (
        db.query(Enrollment)
        .filter(
            Enrollment.student_id == student.id,
            Enrollment.school_year_id == sy.id,
            Enrollment.status == EnrollmentStatus.ACTIVE,
        )
        .all()
    )
    now = utcnow()
    for prev in prev_active:
        prev.status = EnrollmentStatus.TRANSFERRED
        prev.ended_at = now

    enr = Enrollment(
        student_id=student.id,
        section_id=section.id,
        school_year_id=sy.id,
        status=EnrollmentStatus.ACTIVE,
    )
    db.add(enr)
    db.flush()
    log_audit(
        db,
        actor_user_id=current_user.id,
        action="ENROLLMENT_SAVED",
        entity_type="Enrollment",
        entity_id=enr.id,
        new_value={"student_id": student.id, "section_id": section.id, "school_year_id": sy.id},
    )
    db.commit()
    db.refresh(enr)
    return EnrollmentItem(
        id=enr.id,
        student_id=enr.student_id,
        student_number=student.student_number,
        student_name=student.full_name,
        section_id=enr.section_id,
        section_name=section.section_name,
        grade_name=section.grade_level.grade_name,
        school_year_id=enr.school_year_id,
        school_year_name=sy.year_name,
        status=enr.status,
        enrolled_at=enr.enrolled_at,
    )


@router.post("/enrollments/import-csv")
async def import_enrollments_csv(
    section_id: int = Query(...),
    school_year_id: int = Query(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher_or_admin),
) -> dict[str, int]:
    section = db.get(Section, section_id)
    sy = db.get(SchoolYear, school_year_id)
    if not section or not sy:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Section or school year not found")

    raw = await file.read()
    text = raw.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    imported = 0
    for row in reader:
        stud_no = (row.get("student_number") or "").strip()
        full_name = (row.get("full_name") or "").strip()
        if not stud_no or not full_name:
            continue
        student = db.query(Student).filter(Student.student_number == stud_no).first()
        if not student:
            student = Student(
                student_number=stud_no,
                full_name=full_name,
                verification_status=(
                    VerificationStatus.VERIFIED
                    if current_user.role in (UserRole.SUPER_ADMIN, UserRole.SCHOOL_ADMIN)
                    else VerificationStatus.PENDING
                ),
            )
            db.add(student)
            db.flush()
        existing = (
            db.query(Enrollment)
            .filter(
                Enrollment.student_id == student.id,
                Enrollment.section_id == section.id,
                Enrollment.school_year_id == sy.id,
                Enrollment.status == EnrollmentStatus.ACTIVE,
            )
            .first()
        )
        if not existing:
            db.add(
                Enrollment(
                    student_id=student.id,
                    section_id=section.id,
                    school_year_id=sy.id,
                    status=EnrollmentStatus.ACTIVE,
                )
            )
            imported += 1

    log_audit(
        db,
        actor_user_id=current_user.id,
        action="ENROLLMENT_CSV_IMPORTED",
        entity_type="Section",
        entity_id=section.id,
        new_value={"imported_count": imported},
    )
    db.commit()
    return {"imported": imported}


@router.get("/teacher-assignments", response_model=list[TeacherAssignmentItem])
def list_teacher_assignments(
    teacher_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher_or_admin),
) -> list[TeacherAssignmentItem]:
    q = db.query(TeacherAssignment)
    if current_user.role == UserRole.TEACHER and current_user.teacher:
        q = q.filter(TeacherAssignment.teacher_id == current_user.teacher.id)
    elif teacher_id:
        q = q.filter(TeacherAssignment.teacher_id == teacher_id)
    rows = q.all()
    return [
        TeacherAssignmentItem(
            id=a.id,
            teacher_id=a.teacher_id,
            teacher_name=a.teacher.full_name,
            section_id=a.section_id,
            section_name=a.section.section_name,
            grade_name=a.section.grade_level.grade_name,
            subject_id=a.subject_id,
            subject_code=a.subject.subject_code,
            subject_name=a.subject.subject_name,
            school_year_id=a.school_year_id,
            school_year_name=a.school_year.year_name,
        )
        for a in rows
    ]


@router.post("/teacher-assignments", response_model=TeacherAssignmentItem, status_code=status.HTTP_201_CREATED)
def create_teacher_assignment(
    payload: TeacherAssignmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> TeacherAssignmentItem:
    existing = (
        db.query(TeacherAssignment)
        .filter(
            TeacherAssignment.teacher_id == payload.teacher_id,
            TeacherAssignment.section_id == payload.section_id,
            TeacherAssignment.subject_id == payload.subject_id,
            TeacherAssignment.school_year_id == payload.school_year_id,
        )
        .first()
    )
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Assignment already exists")
    a = TeacherAssignment(**payload.model_dump())
    db.add(a)
    db.flush()
    log_audit(
        db,
        actor_user_id=current_user.id,
        action="TEACHER_ASSIGNED",
        entity_type="TeacherAssignment",
        entity_id=a.id,
    )
    db.commit()
    db.refresh(a)
    return TeacherAssignmentItem(
        id=a.id,
        teacher_id=a.teacher_id,
        teacher_name=a.teacher.full_name,
        section_id=a.section_id,
        section_name=a.section.section_name,
        grade_name=a.section.grade_level.grade_name,
        subject_id=a.subject_id,
        subject_code=a.subject.subject_code,
        subject_name=a.subject.subject_name,
        school_year_id=a.school_year_id,
        school_year_name=a.school_year.year_name,
    )


@router.get("/students", response_model=list[StudentItem])
def list_students(
    section_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher_or_admin),
) -> list[StudentItem]:
    q = db.query(Student)
    if current_user.role == UserRole.TEACHER and current_user.teacher:
        assigned_sec_ids = [
            a.section_id
            for a in db.query(TeacherAssignment).filter(
                TeacherAssignment.teacher_id == current_user.teacher.id
            )
        ]
        advised_sec_ids = [
            s.id
            for s in db.query(Section).filter(Section.adviser_teacher_id == current_user.teacher.id)
        ]
        allowed_ids = set(assigned_sec_ids + advised_sec_ids)
        if not allowed_ids:
            return []
        q = q.join(Enrollment).filter(
            Enrollment.section_id.in_(allowed_ids),
            Enrollment.status == EnrollmentStatus.ACTIVE,
        )
    elif section_id:
        q = q.join(Enrollment).filter(
            Enrollment.section_id == section_id,
            Enrollment.status == EnrollmentStatus.ACTIVE,
        )

    students = q.order_by(Student.full_name.asc()).all()
    items: list[StudentItem] = []
    for st in students:
        active_enr = (
            db.query(Enrollment)
            .filter(Enrollment.student_id == st.id, Enrollment.status == EnrollmentStatus.ACTIVE)
            .first()
        )
        items.append(
            StudentItem(
                id=st.id,
                student_number=st.student_number,
                full_name=st.full_name,
                verification_status=st.verification_status,
                grade_level=active_enr.section.grade_level.grade_name if active_enr else None,
                section_name=active_enr.section.section_name if active_enr else None,
                section_id=active_enr.section_id if active_enr else None,
                has_photo=bool(st.photo_path),
            )
        )
    return items


@router.post("/students/{student_id}/verify", response_model=StudentItem)
def verify_student(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher_or_admin),
) -> StudentItem:
    student = db.get(Student, student_id)
    if not student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found")
    student.verification_status = VerificationStatus.VERIFIED
    if student.user and student.user.status == AccountStatus.PENDING:
        student.user.status = AccountStatus.ACTIVE
    has_qr = (
        db.query(StudentQRCode)
        .filter(StudentQRCode.student_id == student.id, StudentQRCode.status == QRStatus.ACTIVE)
        .first()
    )
    if not has_qr:
        issue_qr_for_student(
            db,
            student_id=student.id,
            issued_by_user_id=current_user.id,
            reason="Verified student QR generation",
        )
    log_audit(
        db,
        actor_user_id=current_user.id,
        action="STUDENT_VERIFIED",
        entity_type="Student",
        entity_id=student.id,
    )
    db.commit()
    db.refresh(student)
    return StudentItem(
        id=student.id,
        student_number=student.student_number,
        full_name=student.full_name,
        verification_status=student.verification_status,
        has_photo=bool(student.photo_path),
    )


@router.post("/students/{student_id}/photo")
async def upload_student_photo(
    student_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> dict[str, str]:
    student = db.get(Student, student_id)
    if not student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found")
    if file.content_type not in ("image/jpeg", "image/png", "image/webp"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported image format")

    content = await file.read()
    if len(content) > 2 * 1024 * 1024:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Image exceeds 2MB limit")

    upload_dir = Path(settings.UPLOAD_DIR) / "student_photos"
    upload_dir.mkdir(parents=True, exist_ok=True)
    ext = ".png" if file.content_type == "image/png" else ".jpg"
    dest = upload_dir / f"student_{student.id}{ext}"
    dest.write_bytes(content)

    student.photo_path = str(dest)
    log_audit(
        db,
        actor_user_id=current_user.id,
        action="STUDENT_PHOTO_UPDATED",
        entity_type="Student",
        entity_id=student.id,
    )
    db.commit()
    return {"message": "Student photo uploaded"}


@router.get("/students/{student_id}/photo")
def get_student_photo(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    student = db.get(Student, student_id)
    if not student or not student.photo_path:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Photo not found")

    if current_user.role == UserRole.STUDENT:
        if not current_user.student or current_user.student.id != student_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
    elif current_user.role == UserRole.PARENT_GUARDIAN:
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
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    path = Path(student.photo_path)
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Photo file missing")
    return FileResponse(path)

