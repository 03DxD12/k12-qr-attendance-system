"""Development & demonstration database seeder.

Run with: python -m app.core.seed
"""
from datetime import date, time

from app.core.database import Base, SessionLocal, engine
from app.core.security import hash_password
from app.models.enums import (
    AccountStatus,
    EnrollmentStatus,
    QRStatus,
    SchoolShift,
    SpecialScheduleType,
    UserRole,
    VerificationStatus,
)
from app.models.qr import StudentQRCode
from app.models.schedule import AttendancePolicy, Schedule
from app.models.school import (
    Enrollment,
    GradeLevel,
    SchoolYear,
    Section,
    Subject,
    TeacherAssignment,
)
from app.models.user import (
    ParentGuardian,
    Student,
    StudentGuardian,
    Teacher,
    User,
)
from app.services.attendance_engine import get_default_policy
from app.services.qr_service import issue_qr_for_student


def seed_database() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        # 1. Super Admin
        admin = db.query(User).filter(User.username == "admin").first()
        if not admin:
            admin = User(
                username="admin",
                email="admin@school.edu.ph",
                password_hash=hash_password("AdminPass123!"),
                role=UserRole.SUPER_ADMIN,
                status=AccountStatus.ACTIVE,
            )
            db.add(admin)
            db.flush()

        # 2. Grade Levels (Grade 1 - Grade 12)
        for i in range(1, 13):
            g_name = f"Grade {i}"
            if not db.query(GradeLevel).filter(GradeLevel.level_order == i).first():
                db.add(GradeLevel(grade_name=g_name, level_order=i))
        db.flush()

        # 3. Active School Year
        sy = db.query(SchoolYear).filter(SchoolYear.year_name == "2026-2027").first()
        if not sy:
            sy = SchoolYear(
                year_name="2026-2027",
                start_date=date(2026, 6, 1),
                end_date=date(2027, 3, 31),
                is_active=True,
            )
            db.add(sy)
            db.flush()

        g10 = db.query(GradeLevel).filter(GradeLevel.level_order == 10).first()

        # 4. Demo Teacher
        t_user = db.query(User).filter(User.username == "teacher_demo").first()
        if not t_user:
            t_user = User(
                username="teacher_demo",
                email="teacher.demo@school.edu.ph",
                password_hash=hash_password("TeacherPass123!"),
                role=UserRole.TEACHER,
                status=AccountStatus.ACTIVE,
            )
            db.add(t_user)
            db.flush()
            teacher = Teacher(
                user_id=t_user.id,
                employee_number="DEMO-EMP-001",
                full_name="Demo Teacher (Ms. Reyes)",
                is_adviser=True,
            )
            db.add(teacher)
            db.flush()
        else:
            teacher = t_user.teacher

        # 5. Demo Gate Personnel
        if not db.query(User).filter(User.username == "gate_demo").first():
            db.add(
                User(
                    username="gate_demo",
                    email="gate.demo@school.edu.ph",
                    password_hash=hash_password("GatePass123!"),
                    role=UserRole.ATTENDANCE_PERSONNEL,
                    status=AccountStatus.ACTIVE,
                )
            )

        # 6. Sections & Subjects
        sec_rizal = (
            db.query(Section)
            .filter(Section.grade_level_id == g10.id, Section.section_name == "Rizal")
            .first()
        )
        if not sec_rizal:
            sec_rizal = Section(
                grade_level_id=g10.id, section_name="Rizal", adviser_teacher_id=teacher.id
            )
            db.add(sec_rizal)
            db.flush()

        for code, name in [("MATH10", "Mathematics 10"), ("SCI10", "Science 10"), ("ENG10", "English 10")]:
            subj = db.query(Subject).filter(Subject.subject_code == code).first()
            if not subj:
                subj = Subject(subject_code=code, subject_name=name, grade_level_id=g10.id)
                db.add(subj)
                db.flush()
            if not (
                db.query(TeacherAssignment)
                .filter(
                    TeacherAssignment.teacher_id == teacher.id,
                    TeacherAssignment.section_id == sec_rizal.id,
                    TeacherAssignment.subject_id == subj.id,
                    TeacherAssignment.school_year_id == sy.id,
                )
                .first()
            ):
                db.add(
                    TeacherAssignment(
                        teacher_id=teacher.id,
                        section_id=sec_rizal.id,
                        subject_id=subj.id,
                        school_year_id=sy.id,
                    )
                )

        # 7. Default Policy & Regular Morning Schedule
        policy = get_default_policy(db)
        if not db.query(Schedule).filter(Schedule.name == "Default Morning Gate Schedule").first():
            db.add(
                Schedule(
                    name="Default Morning Gate Schedule",
                    school_year_id=sy.id,
                    policy_id=policy.id,
                    school_shift=SchoolShift.MORNING,
                    schedule_type=SpecialScheduleType.REGULAR,
                    applicable_days="MON,TUE,WED,THU,FRI,SAT",
                    start_time=time(7, 30),
                    official_arrival_time=time(7, 30),
                    grace_period_minutes=10,
                    late_threshold_time=time(7, 45),
                    attendance_cutoff_time=time(9, 30),
                    scheduled_dismissal_time=time(16, 0),
                    time_out_window_start=time(15, 30),
                    time_out_window_end=time(18, 0),
                )
            )

        # 8. Demo Student + Active QR
        s_user = db.query(User).filter(User.username == "student_demo").first()
        if not s_user:
            s_user = User(
                username="student_demo",
                email="student.demo@school.edu.ph",
                password_hash=hash_password("StudentPass123!"),
                role=UserRole.STUDENT,
                status=AccountStatus.ACTIVE,
            )
            db.add(s_user)
            db.flush()
            student = Student(
                user_id=s_user.id,
                student_number="2026-0001",
                full_name="Demo Student (Juan Dela Cruz)",
                verification_status=VerificationStatus.VERIFIED,
            )
            db.add(student)
            db.flush()
            db.add(
                Enrollment(
                    student_id=student.id,
                    section_id=sec_rizal.id,
                    school_year_id=sy.id,
                    status=EnrollmentStatus.ACTIVE,
                )
            )
            issue_qr_for_student(
                db,
                student_id=student.id,
                issued_by_user_id=admin.id,
                reason="Demo initial QR",
            )
        else:
            student = s_user.student

        # 9. Demo Parent
        p_user = db.query(User).filter(User.username == "parent_demo").first()
        if not p_user:
            p_user = User(
                username="parent_demo",
                email="parent.demo@home.ph",
                password_hash=hash_password("ParentPass123!"),
                role=UserRole.PARENT_GUARDIAN,
                status=AccountStatus.ACTIVE,
            )
            db.add(p_user)
            db.flush()
            parent = ParentGuardian(user_id=p_user.id, full_name="Demo Parent (Mrs. Dela Cruz)")
            db.add(parent)
            db.flush()
            db.add(
                StudentGuardian(
                    student_id=student.id,
                    guardian_id=parent.id,
                    relationship_type="Mother",
                    verification_status=VerificationStatus.VERIFIED,
                    verified_by_user_id=admin.id,
                )
            )

        db.commit()
        print("Database seeded successfully.")
    finally:
        db.close()


if __name__ == "__main__":
    seed_database()

