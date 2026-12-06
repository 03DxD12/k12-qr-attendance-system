from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.permissions import ACCESS_COOKIE_NAME, get_current_user
from app.core.security import create_access_token
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    LoginResponse,
    ParentRegisterRequest,
    RegistrationResponse,
    StudentRegisterRequest,
    TeacherRegisterRequest,
    UserMeResponse,
)
from app.services.audit_service import log_audit
from app.services.auth_service import (
    authenticate_user,
    build_user_me,
    register_parent,
    register_student,
    register_teacher,
)

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])
settings = get_settings()


@router.post("/login", response_model=LoginResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> LoginResponse:
    ip = request.client.host if request.client else None
    user = authenticate_user(
        db,
        username_or_email=payload.username_or_email,
        password=payload.password,
        ip_address=ip,
    )
    token = create_access_token(subject=user.id, role=user.role.value)
    response.set_cookie(
        key=ACCESS_COOKIE_NAME,
        value=token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite="lax",
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
    )
    return LoginResponse(user=build_user_me(user), access_token=token)


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    ip = request.client.host if request.client else None
    log_audit(
        db,
        actor_user_id=current_user.id,
        action="LOGOUT",
        entity_type="User",
        entity_id=current_user.id,
        ip_address=ip,
    )
    db.commit()
    response.delete_cookie(key=ACCESS_COOKIE_NAME, path="/")
    return {"message": "Logged out successfully"}


@router.get("/me", response_model=UserMeResponse)
def get_me(current_user: User = Depends(get_current_user)) -> UserMeResponse:
    return build_user_me(current_user)


@router.post("/register/teacher", response_model=RegistrationResponse, status_code=status.HTTP_201_CREATED)
def register_teacher_endpoint(
    payload: TeacherRegisterRequest,
    db: Session = Depends(get_db),
) -> RegistrationResponse:
    user = register_teacher(db, payload)
    return RegistrationResponse(
        message="Teacher registration submitted and pending administrator approval",
        user_id=user.id,
        status=user.status,
    )


@router.post("/register/student", response_model=RegistrationResponse, status_code=status.HTTP_201_CREATED)
def register_student_endpoint(
    payload: StudentRegisterRequest,
    db: Session = Depends(get_db),
) -> RegistrationResponse:
    user = register_student(db, payload)
    return RegistrationResponse(
        message="Student registration submitted and pending verification",
        user_id=user.id,
        status=user.status,
    )


@router.post("/register/parent", response_model=RegistrationResponse, status_code=status.HTTP_201_CREATED)
def register_parent_endpoint(
    payload: ParentRegisterRequest,
    db: Session = Depends(get_db),
) -> RegistrationResponse:
    user = register_parent(db, payload)
    return RegistrationResponse(
        message="Parent/Guardian registration submitted and pending relationship verification",
        user_id=user.id,
        status=user.status,
    )

