from datetime import date

from app.core.security import hash_password
from app.models.enums import AccountStatus, UserRole
from app.models.school import GradeLevel, SchoolYear, Section
from app.models.user import User


def _seed_admin(db) -> User:
    admin_user = User(
        username="superadmin",
        email="admin@school.edu.ph",
        password_hash=hash_password("AdminPass123!"),
        role=UserRole.SUPER_ADMIN,
        status=AccountStatus.ACTIVE,
    )
    db.add(admin_user)
    db.commit()
    db.refresh(admin_user)
    return admin_user


def _login(client, username_or_email: str, password: str):
    return client.post(
        "/api/v1/auth/login",
        json={"username_or_email": username_or_email, "password": password},
    )


def test_admin_login_and_rbac(client, db_session):
    _seed_admin(db_session)
    resp = _login(client, "superadmin", "AdminPass123!")
    assert resp.status_code == 200
    assert resp.json()["user"]["role"] == "SUPER_ADMIN"

    me_resp = client.get("/api/v1/auth/me")
    assert me_resp.status_code == 200
    assert me_resp.json()["username"] == "superadmin"

    users_resp = client.get("/api/v1/admin/users")
    assert users_resp.status_code == 200
    assert len(users_resp.json()) == 1


def test_login_lockout_after_failed_attempts(client, db_session):
    _seed_admin(db_session)
    for _ in range(5):
        r = _login(client, "superadmin", "WrongPassword!")
        assert r.status_code == 401

    locked_resp = _login(client, "superadmin", "AdminPass123!")
    assert locked_resp.status_code == 429


def test_teacher_registration_approval_and_rbac(client, db_session):
    _seed_admin(db_session)

    reg = client.post(
        "/api/v1/auth/register/teacher",
        json={
            "full_name": "Maria Santos",
            "employee_number": "EMP-1001",
            "email": "maria.santos@school.edu.ph",
            "username": "msantos",
            "password": "TeacherPass123!",
        },
    )
    assert reg.status_code == 201
    teacher_user_id = reg.json()["user_id"]
    assert reg.json()["status"] == "PENDING"

    # Pending teacher cannot login
    assert _login(client, "msantos", "TeacherPass123!").status_code == 403

    # Admin logs in and approves teacher
    assert _login(client, "superadmin", "AdminPass123!").status_code == 200
    app_resp = client.post(f"/api/v1/admin/users/{teacher_user_id}/approve")
    assert app_resp.status_code == 200
    assert app_resp.json()["status"] == "ACTIVE"

    # Teacher can now login
    t_login = _login(client, "msantos", "TeacherPass123!")
    assert t_login.status_code == 200

    # Teacher cannot access admin endpoints
    assert client.get("/api/v1/admin/users").status_code == 403


def test_student_registration_and_suspension(client, db_session):
    _seed_admin(db_session)
    sy = SchoolYear(
        year_name="2026-2027",
        start_date=date(2026, 6, 1),
        end_date=date(2027, 3, 31),
        is_active=True,
    )
    gl = GradeLevel(grade_name="Grade 10", level_order=10)
    db_session.add_all([sy, gl])
    db_session.flush()
    sec = Section(grade_level_id=gl.id, section_name="Rizal")
    db_session.add(sec)
    db_session.commit()

    reg = client.post(
        "/api/v1/auth/register/student",
        json={
            "student_number": "2026-0001",
            "full_name": "Juan Dela Cruz",
            "grade_level_id": gl.id,
            "section_id": sec.id,
            "school_year_id": sy.id,
            "email": "juan@student.edu.ph",
            "username": "juandelacruz",
            "password": "StudentPass123!",
        },
    )
    assert reg.status_code == 201
    stud_user_id = reg.json()["user_id"]

    # Duplicate student number rejected
    dup = client.post(
        "/api/v1/auth/register/student",
        json={
            "student_number": "2026-0001",
            "full_name": "Another Student",
            "grade_level_id": gl.id,
            "section_id": sec.id,
            "school_year_id": sy.id,
            "email": "other@student.edu.ph",
            "username": "otherstud",
            "password": "StudentPass123!",
        },
    )
    assert dup.status_code == 409

    # Approve then suspend
    _login(client, "superadmin", "AdminPass123!")
    assert client.post(f"/api/v1/admin/users/{stud_user_id}/approve").status_code == 200
    assert _login(client, "juandelacruz", "StudentPass123!").status_code == 200

    _login(client, "superadmin", "AdminPass123!")
    assert client.post(f"/api/v1/admin/users/{stud_user_id}/suspend").status_code == 200
    assert _login(client, "juandelacruz", "StudentPass123!").status_code == 403

