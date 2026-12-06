from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from app.core.security import generate_random_token, hash_password, hash_token
from app.models.attendance import (
    AttendanceEvent,
    ClassroomAttendanceRecord,
    DailyAttendanceSummary,
)
from app.models.enums import (
    AccountStatus,
    AttendanceStatus,
    DeviceStatus,
    EnrollmentStatus,
    GateEventType,
    SchoolShift,
    SpecialScheduleType,
    UserRole,
    VerificationStatus,
)
from app.models.schedule import AttendancePolicy, Schedule
from app.models.school import (
    Enrollment,
    GradeLevel,
    SchoolYear,
    Section,
    Subject,
    TeacherAssignment,
)
from app.models.system import AuditLog
from app.models.user import (
    AuthorizedDevice,
    ParentGuardian,
    Student,
    StudentGuardian,
    Teacher,
    User,
)
from app.services.attendance_engine import evaluate_daily_status, school_today
from app.services.qr_service import issue_qr_for_student, revoke_qr_for_student

MANILA = ZoneInfo("Asia/Manila")


def _login(client, username: str, password: str):
    return client.post(
        "/api/v1/auth/login",
        json={"username_or_email": username, "password": password},
    )


def _setup_school(db):
    admin = User(
        username="admin",
        email="admin@school.edu.ph",
        password_hash=hash_password("AdminPass123!"),
        role=UserRole.SUPER_ADMIN,
        status=AccountStatus.ACTIVE,
    )
    gate_user = User(
        username="gate1",
        email="gate1@school.edu.ph",
        password_hash=hash_password("GatePass123!"),
        role=UserRole.ATTENDANCE_PERSONNEL,
        status=AccountStatus.ACTIVE,
    )
    teacher_user = User(
        username="teacher1",
        email="teacher1@school.edu.ph",
        password_hash=hash_password("TeacherPass123!"),
        role=UserRole.TEACHER,
        status=AccountStatus.ACTIVE,
    )
    stud_user = User(
        username="student1",
        email="student1@school.edu.ph",
        password_hash=hash_password("StudentPass123!"),
        role=UserRole.STUDENT,
        status=AccountStatus.ACTIVE,
    )
    other_stud_user = User(
        username="student2",
        email="student2@school.edu.ph",
        password_hash=hash_password("StudentPass123!"),
        role=UserRole.STUDENT,
        status=AccountStatus.ACTIVE,
    )
    db.add_all([admin, gate_user, teacher_user, stud_user, other_stud_user])
    db.flush()

    teacher = Teacher(
        user_id=teacher_user.id,
        employee_number="EMP-001",
        full_name="Mr. Santos",
        is_adviser=True,
    )
    stud1 = Student(
        user_id=stud_user.id,
        student_number="2026-0001",
        full_name="Juan Dela Cruz",
        verification_status=VerificationStatus.VERIFIED,
    )
    stud2 = Student(
        user_id=other_stud_user.id,
        student_number="2026-0002",
        full_name="Pedro Penduko",
        verification_status=VerificationStatus.VERIFIED,
    )
    db.add_all([teacher, stud1, stud2])
    db.flush()

    sy = SchoolYear(
        year_name="2026-2027",
        start_date=date(2026, 1, 1),
        end_date=date(2027, 12, 31),
        is_active=True,
    )
    gl = GradeLevel(grade_name="Grade 10", level_order=10)
    db.add_all([sy, gl])
    db.flush()

    sec1 = Section(grade_level_id=gl.id, section_name="Rizal", adviser_teacher_id=teacher.id)
    sec2 = Section(grade_level_id=gl.id, section_name="Bonifacio")
    subj = Subject(subject_code="MATH10", subject_name="Mathematics 10", grade_level_id=gl.id)
    db.add_all([sec1, sec2, subj])
    db.flush()

    db.add_all(
        [
            Enrollment(
                student_id=stud1.id,
                section_id=sec1.id,
                school_year_id=sy.id,
                status=EnrollmentStatus.ACTIVE,
            ),
            Enrollment(
                student_id=stud2.id,
                section_id=sec2.id,
                school_year_id=sy.id,
                status=EnrollmentStatus.ACTIVE,
            ),
            TeacherAssignment(
                teacher_id=teacher.id,
                section_id=sec1.id,
                subject_id=subj.id,
                school_year_id=sy.id,
            ),
        ]
    )
    db.flush()

    _, tok1 = issue_qr_for_student(db, student_id=stud1.id, issued_by_user_id=admin.id)
    _, tok2 = issue_qr_for_student(db, student_id=stud2.id, issued_by_user_id=admin.id)
    db.commit()

    return {
        "admin": admin,
        "gate_user": gate_user,
        "teacher": teacher,
        "teacher_user": teacher_user,
        "stud1": stud1,
        "stud2": stud2,
        "tok1": tok1,
        "tok2": tok2,
        "sy": sy,
        "sec1": sec1,
        "sec2": sec2,
        "subj": subj,
    }


def test_gate_attendance_time_in_out_duplicates_and_temp_departure(client, db_session):
    ctx = _setup_school(db_session)
    assert _login(client, "gate1", "GatePass123!").status_code == 200

    # Time-Out without Time-In rejected
    r_no_in = client.post(
        "/api/v1/gate-attendance/scan",
        json={"qr_payload": ctx["tok1"], "event_type": "TIME_OUT"},
    )
    assert r_no_in.status_code == 400

    # Valid Time-In
    r_in = client.post(
        "/api/v1/gate-attendance/scan",
        json={"qr_payload": f"https://attend.school.local/q/{ctx['tok1']}", "event_type": "TIME_IN"},
    )
    assert r_in.status_code == 200
    assert r_in.json()["student_number"] == "2026-0001"

    # Duplicate Time-In rejected
    r_dup = client.post(
        "/api/v1/gate-attendance/scan",
        json={"qr_payload": ctx["tok1"], "event_type": "TIME_IN"},
    )
    assert r_dup.status_code == 409

    # Temporary departure + Re-entry
    assert (
        client.post(
            "/api/v1/gate-attendance/scan",
            json={"qr_payload": ctx["tok1"], "event_type": "TEMP_OUT"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/v1/gate-attendance/scan",
            json={"qr_payload": ctx["tok1"], "event_type": "RE_ENTRY"},
        ).status_code
        == 200
    )

    # Valid Time-Out
    r_out = client.post(
        "/api/v1/gate-attendance/scan",
        json={"qr_payload": ctx["tok1"], "event_type": "TIME_OUT"},
    )
    assert r_out.status_code == 200

    # Duplicate Time-Out rejected
    assert (
        client.post(
            "/api/v1/gate-attendance/scan",
            json={"qr_payload": ctx["tok1"], "event_type": "TIME_OUT"},
        ).status_code
        == 409
    )


def test_invalid_revoked_unverified_suspended_qr_and_unauthorized_device(client, db_session):
    ctx = _setup_school(db_session)
    assert _login(client, "gate1", "GatePass123!").status_code == 200

    # Invalid QR
    assert (
        client.post(
            "/api/v1/gate-attendance/scan",
            json={"qr_payload": "invalid-token-1234567890", "event_type": "TIME_IN"},
        ).status_code
        == 404
    )

    # Unauthorized device token
    assert (
        client.post(
            "/api/v1/gate-attendance/scan",
            headers={"X-Device-Token": "bogus-device-token"},
            json={"qr_payload": ctx["tok1"], "event_type": "TIME_IN"},
        ).status_code
        == 403
    )

    # Authorized device works
    dev_tok = generate_random_token(24)
    db_session.add(
        AuthorizedDevice(
            device_name="Main Gate 1",
            device_type="GATE_SCANNER",
            device_token_hash=hash_token(dev_tok),
            status=DeviceStatus.ACTIVE,
        )
    )
    db_session.commit()

    # Revoked QR rejected
    revoke_qr_for_student(
        db_session, student_id=ctx["stud1"].id, actor_user_id=ctx["admin"].id, reason="Lost"
    )
    db_session.commit()
    assert (
        client.post(
            "/api/v1/gate-attendance/scan",
            headers={"X-Device-Token": dev_tok},
            json={"qr_payload": ctx["tok1"], "event_type": "TIME_IN"},
        ).status_code
        == 403
    )

    # Suspended student rejected
    ctx["stud2"].user.status = AccountStatus.SUSPENDED
    db_session.commit()
    assert (
        client.post(
            "/api/v1/gate-attendance/scan",
            json={"qr_payload": ctx["tok2"], "event_type": "TIME_IN"},
        ).status_code
        == 403
    )

    # Unverified student rejected
    ctx["stud2"].user.status = AccountStatus.ACTIVE
    ctx["stud2"].verification_status = VerificationStatus.PENDING
    db_session.commit()
    assert (
        client.post(
            "/api/v1/gate-attendance/scan",
            json={"qr_payload": ctx["tok2"], "event_type": "TIME_IN"},
        ).status_code
        == 403
    )


def test_classroom_attendance_separation_and_section_scope(client, db_session):
    ctx = _setup_school(db_session)

    # Gate Time-In for stud1 does NOT create classroom attendance
    assert _login(client, "gate1", "GatePass123!").status_code == 200
    assert (
        client.post(
            "/api/v1/gate-attendance/scan",
            json={"qr_payload": ctx["tok1"], "event_type": "TIME_IN"},
        ).status_code
        == 200
    )
    assert db_session.query(ClassroomAttendanceRecord).count() == 0

    # Teacher cannot open session for unassigned section (sec2)
    assert _login(client, "teacher1", "TeacherPass123!").status_code == 200
    bad_sess = client.post(
        "/api/v1/classroom-attendance/sessions",
        json={
            "section_id": ctx["sec2"].id,
            "subject_id": ctx["subj"].id,
            "school_year_id": ctx["sy"].id,
        },
    )
    assert bad_sess.status_code == 403

    # Teacher opens session for assigned sec1
    good_sess = client.post(
        "/api/v1/classroom-attendance/sessions",
        json={
            "section_id": ctx["sec1"].id,
            "subject_id": ctx["subj"].id,
            "school_year_id": ctx["sy"].id,
        },
    )
    assert good_sess.status_code == 201
    sess_id = good_sess.json()["id"]

    # Student from another section (stud2 in sec2) rejected
    wrong_sec = client.post(
        f"/api/v1/classroom-attendance/sessions/{sess_id}/scan",
        json={"qr_payload": ctx["tok2"]},
    )
    assert wrong_sec.status_code == 403

    # Valid student scan in sec1
    ok_scan = client.post(
        f"/api/v1/classroom-attendance/sessions/{sess_id}/scan",
        json={"qr_payload": ctx["tok1"]},
    )
    assert ok_scan.status_code == 200
    assert ok_scan.json()["status"] == "PRESENT"

    # Duplicate scan in same session rejected
    dup_scan = client.post(
        f"/api/v1/classroom-attendance/sessions/{sess_id}/scan",
        json={"qr_payload": ctx["tok1"]},
    )
    assert dup_scan.status_code == 409

    # Close session
    close_resp = client.post(f"/api/v1/classroom-attendance/sessions/{sess_id}/close")
    assert close_resp.status_code == 200
    assert close_resp.json()["status"] == "CLOSED"


def test_attendance_engine_late_early_incomplete_absent_and_holiday():
    policy = AttendancePolicy(
        name="Standard",
        grace_period_minutes=10,
        late_threshold_minutes=15,
        attendance_cutoff_minutes=120,
        early_departure_grace_minutes=10,
        require_time_out=True,
    )
    sched = Schedule(
        name="Regular Morning",
        school_year_id=1,
        school_shift=SchoolShift.MORNING,
        schedule_type=SpecialScheduleType.REGULAR,
        applicable_days="MON,TUE,WED,THU,FRI",
        start_time=time(7, 30),
        official_arrival_time=time(7, 30),
        grace_period_minutes=10,
        late_threshold_time=time(7, 45),
        attendance_cutoff_time=time(9, 30),
        scheduled_dismissal_time=time(16, 0),
        time_out_window_end=time(17, 0),
    )
    d = date(2026, 12, 7)

    # 1. Late arrival
    late_in = AttendanceEvent(
        student_id=1,
        attendance_date=d,
        event_type=GateEventType.TIME_IN,
        server_timestamp=datetime(2026, 12, 7, 8, 5, tzinfo=MANILA),
    )
    ok_out = AttendanceEvent(
        student_id=1,
        attendance_date=d,
        event_type=GateEventType.TIME_OUT,
        server_timestamp=datetime(2026, 12, 7, 16, 5, tzinfo=MANILA),
    )
    _, _, st_late = evaluate_daily_status(
        events=[late_in, ok_out],
        schedule=sched,
        policy=policy,
        target_date=d,
        reference_now_local=datetime(2026, 12, 7, 16, 10, tzinfo=MANILA),
    )
    assert st_late == AttendanceStatus.LATE

    # 2. Early departure
    on_time_in = AttendanceEvent(
        student_id=1,
        attendance_date=d,
        event_type=GateEventType.TIME_IN,
        server_timestamp=datetime(2026, 12, 7, 7, 20, tzinfo=MANILA),
    )
    early_out = AttendanceEvent(
        student_id=1,
        attendance_date=d,
        event_type=GateEventType.TIME_OUT,
        server_timestamp=datetime(2026, 12, 7, 14, 0, tzinfo=MANILA),
    )
    _, _, st_early = evaluate_daily_status(
        events=[on_time_in, early_out],
        schedule=sched,
        policy=policy,
        target_date=d,
        reference_now_local=datetime(2026, 12, 7, 16, 10, tzinfo=MANILA),
    )
    assert st_early == AttendanceStatus.EARLY_DEPARTURE

    # 3. Missing Time-Out after window -> INCOMPLETE
    _, _, st_inc = evaluate_daily_status(
        events=[on_time_in],
        schedule=sched,
        policy=policy,
        target_date=d,
        reference_now_local=datetime(2026, 12, 7, 18, 0, tzinfo=MANILA),
    )
    assert st_inc == AttendanceStatus.INCOMPLETE

    # 4. No Time-In after cutoff -> ABSENT
    _, _, st_abs = evaluate_daily_status(
        events=[],
        schedule=sched,
        policy=policy,
        target_date=d,
        reference_now_local=datetime(2026, 12, 7, 10, 0, tzinfo=MANILA),
    )
    assert st_abs == AttendanceStatus.ABSENT

    # 5. Holiday -> EXCUSED
    sched.schedule_type = SpecialScheduleType.HOLIDAY
    _, _, st_hol = evaluate_daily_status(
        events=[],
        schedule=sched,
        policy=policy,
        target_date=d,
        reference_now_local=datetime(2026, 12, 7, 10, 0, tzinfo=MANILA),
    )
    assert st_hol == AttendanceStatus.EXCUSED


def test_correction_request_audit_and_parent_verification(client, db_session):
    ctx = _setup_school(db_session)

    # Create a daily summary for stud1 marked ABSENT
    summary = DailyAttendanceSummary(
        student_id=ctx["stud1"].id,
        attendance_date=school_today(),
        calculated_status=AttendanceStatus.ABSENT,
    )
    db_session.add(summary)

    # Create unverified parent
    p_user = User(
        username="parent1",
        email="parent1@home.ph",
        password_hash=hash_password("ParentPass123!"),
        role=UserRole.PARENT_GUARDIAN,
        status=AccountStatus.ACTIVE,
    )
    db_session.add(p_user)
    db_session.flush()
    parent = ParentGuardian(user_id=p_user.id, full_name="Mrs. Dela Cruz")
    db_session.add(parent)
    db_session.flush()
    link = StudentGuardian(
        student_id=ctx["stud1"].id,
        guardian_id=parent.id,
        relationship_type="Mother",
        verification_status=VerificationStatus.PENDING,
    )
    db_session.add(link)
    db_session.commit()

    # Unverified parent denied access to child's attendance
    assert _login(client, "parent1", "ParentPass123!").status_code == 200
    assert (
        client.get(f"/api/v1/parent/children/{ctx['stud1'].id}/attendance").status_code == 403
    )

    # Student submits correction request
    assert _login(client, "student1", "StudentPass123!").status_code == 200
    corr = client.post(
        "/api/v1/corrections/",
        json={
            "target_type": "DAILY_SUMMARY",
            "target_record_id": summary.id,
            "requested_status": "EXCUSED",
            "reason": "Medical certificate submitted to adviser",
        },
    )
    assert corr.status_code == 201
    corr_id = corr.json()["id"]

    # Student cannot approve own correction
    assert client.post(f"/api/v1/corrections/{corr_id}/approve", json={}).status_code == 403

    # Teacher approves correction -> updates record & writes audit log
    assert _login(client, "teacher1", "TeacherPass123!").status_code == 200
    app_corr = client.post(
        f"/api/v1/corrections/{corr_id}/approve",
        json={"review_notes": "Verified medical certificate"},
    )
    assert app_corr.status_code == 200
    assert app_corr.json()["status"] == "APPROVED"

    db_session.refresh(summary)
    assert summary.calculated_status == AttendanceStatus.EXCUSED
    audit = (
        db_session.query(AuditLog)
        .filter(AuditLog.action == "ATTENDANCE_CORRECTION_APPROVED")
        .first()
    )
    assert audit is not None
    assert "ABSENT" in (audit.old_value_json or "")
    assert "EXCUSED" in (audit.new_value_json or "")

    # Admin verifies parent link & tests exports
    assert _login(client, "admin", "AdminPass123!").status_code == 200
    assert client.post(f"/api/v1/admin/parent-links/{link.id}/verify").status_code == 200
    assert client.get("/api/v1/reports/export/csv").status_code == 200
    assert client.get("/api/v1/reports/export/xlsx").status_code == 200
    assert client.get("/api/v1/reports/export/pdf").status_code == 200

    # Verified parent can now view child's attendance
    assert _login(client, "parent1", "ParentPass123!").status_code == 200
    p_att = client.get(f"/api/v1/parent/children/{ctx['stud1'].id}/attendance")
    assert p_att.status_code == 200
    assert len(p_att.json()["daily_history"]) == 1


def test_offline_sync_idempotency_and_concurrent_scans(client, db_session):
    ctx = _setup_school(db_session)
    assert _login(client, "gate1", "GatePass123!").status_code == 200

    # Offline batch sync: two events with same client_event_id -> idempotent, only 1 event created
    sync_resp = client.post(
        "/api/v1/gate-attendance/sync",
        json={
            "events": [
                {
                    "qr_payload": ctx["tok1"],
                    "event_type": "TIME_IN",
                    "client_event_id": "offline-uuid-1",
                },
                {
                    "qr_payload": ctx["tok1"],
                    "event_type": "TIME_IN",
                    "client_event_id": "offline-uuid-1",
                },
            ]
        },
    )
    assert sync_resp.status_code == 200
    assert all(r["status"] == "SYNCED" for r in sync_resp.json())
    assert db_session.query(AttendanceEvent).filter(AttendanceEvent.student_id == ctx["stud1"].id).count() == 1

    # Concurrent scans for stud2: only 1 Time-In accepted, others 409
    def _scan_stud2():
        return client.post(
            "/api/v1/gate-attendance/scan",
            json={"qr_payload": ctx["tok2"], "event_type": "TIME_IN"},
        ).status_code

    with ThreadPoolExecutor(max_workers=4) as pool:
        codes = list(pool.map(lambda _: _scan_stud2(), range(4)))

    assert codes.count(200) == 1
    assert codes.count(409) == 3


def test_kiosk_device_token_scan_without_user_session(client, db_session):
    ctx = _setup_school(db_session)
    dev_tok = generate_random_token(24)
    db_session.add(
        AuthorizedDevice(
            device_name="Home Kiosk Scanner",
            device_type="GATE_KIOSK",
            device_token_hash=hash_token(dev_tok),
            status=DeviceStatus.ACTIVE,
        )
    )
    db_session.commit()

    # Unauthenticated scan without device token rejected
    assert (
        client.post(
            "/api/v1/gate-attendance/scan",
            json={"qr_payload": ctx["tok1"], "event_type": "TIME_IN"},
        ).status_code
        == 401
    )

    # Kiosk scan with valid X-Device-Token succeeds
    kiosk_resp = client.post(
        "/api/v1/gate-attendance/scan",
        headers={"X-Device-Token": dev_tok},
        json={"qr_payload": ctx["tok1"], "event_type": "TIME_IN"},
    )
    assert kiosk_resp.status_code == 200
    assert kiosk_resp.json()["student_number"] == "2026-0001"

