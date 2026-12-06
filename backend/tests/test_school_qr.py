from datetime import date

import pytest
from fastapi import HTTPException

from app.core.security import hash_password
from app.models.enums import AccountStatus, EnrollmentStatus, QRStatus, UserRole
from app.models.qr import StudentQRCode
from app.models.school import Enrollment, GradeLevel, SchoolYear, Section
from app.models.user import User
from app.services.qr_service import issue_qr_for_student, resolve_qr_student, revoke_qr_for_student


def _login(client, username: str, password: str):
    return client.post(
        "/api/v1/auth/login",
        json={"username_or_email": username, "password": password},
    )


def test_school_setup_enrollment_transfer_and_qr_lifecycle(client, db_session):
    admin = User(
        username="admin1",
        email="admin1@school.edu.ph",
        password_hash=hash_password("AdminPass123!"),
        role=UserRole.SUPER_ADMIN,
        status=AccountStatus.ACTIVE,
    )
    db_session.add(admin)
    db_session.commit()

    assert _login(client, "admin1", "AdminPass123!").status_code == 200

    sy_resp = client.post(
        "/api/v1/school/academic-years",
        json={
            "year_name": "2026-2027",
            "start_date": "2026-06-01",
            "end_date": "2027-03-31",
            "is_active": True,
        },
    )
    assert sy_resp.status_code == 201
    sy_id = sy_resp.json()["id"]

    gl_resp = client.post(
        "/api/v1/school/grade-levels",
        json={"grade_name": "Grade 10", "level_order": 10},
    )
    assert gl_resp.status_code == 201
    gl_id = gl_resp.json()["id"]

    sec1_resp = client.post(
        "/api/v1/school/sections",
        json={"grade_level_id": gl_id, "section_name": "Rizal"},
    )
    sec2_resp = client.post(
        "/api/v1/school/sections",
        json={"grade_level_id": gl_id, "section_name": "Bonifacio"},
    )
    assert sec1_resp.status_code == 201
    assert sec2_resp.status_code == 201
    sec1_id = sec1_resp.json()["id"]
    sec2_id = sec2_resp.json()["id"]

    # Register student
    reg = client.post(
        "/api/v1/auth/register/student",
        json={
            "student_number": "2026-0001",
            "full_name": "Juan Dela Cruz",
            "grade_level_id": gl_id,
            "section_id": sec1_id,
            "school_year_id": sy_id,
            "email": "juan@student.edu.ph",
            "username": "juandelacruz",
            "password": "StudentPass123!",
        },
    )
    assert reg.status_code == 201
    stud_user_id = reg.json()["user_id"]

    # Approve student -> automatically issues QR
    app_resp = client.post(f"/api/v1/admin/users/{stud_user_id}/approve")
    assert app_resp.status_code == 200

    # Transfer section -> preserves previous enrollment as TRANSFERRED
    enr_resp = client.post(
        "/api/v1/school/enrollments",
        json={
            "student_number": "2026-0001",
            "section_id": sec2_id,
            "school_year_id": sy_id,
        },
    )
    assert enr_resp.status_code == 201
    assert enr_resp.json()["section_name"] == "Bonifacio"

    all_enr = db_session.query(Enrollment).all()
    assert len(all_enr) == 2
    statuses = {e.section_id: e.status for e in all_enr}
    assert statuses[sec1_id] == EnrollmentStatus.TRANSFERRED
    assert statuses[sec2_id] == EnrollmentStatus.ACTIVE

    # Student views & downloads their QR PNG
    assert _login(client, "juandelacruz", "StudentPass123!").status_code == 200
    my_qr = client.get("/api/v1/qr/my-qr")
    assert my_qr.status_code == 200
    assert my_qr.json()["qr_status"] == "ACTIVE"
    img_resp = client.get("/api/v1/qr/my-qr/image")
    assert img_resp.status_code == 200
    assert img_resp.headers["content-type"] == "image/png"

    # QR replacement invalidates previous token, revocation invalidates new token
    student_id = my_qr.json()["student_id"]
    qr1, tok1 = issue_qr_for_student(db_session, student_id=student_id, issued_by_user_id=admin.id)
    db_session.commit()
    assert resolve_qr_student(db_session, f"https://attend.school.local/q/{tok1}").id == student_id

    qr2, tok2 = issue_qr_for_student(db_session, student_id=student_id, issued_by_user_id=admin.id)
    db_session.commit()
    with pytest.raises(HTTPException) as exc:
        resolve_qr_student(db_session, tok1)
    assert exc.value.status_code == 403
    assert resolve_qr_student(db_session, tok2).id == student_id

    revoke_qr_for_student(db_session, student_id=student_id, actor_user_id=admin.id, reason="Lost ID")
    db_session.commit()
    with pytest.raises(HTTPException) as exc2:
        resolve_qr_student(db_session, tok2)
    assert exc2.value.status_code == 403

