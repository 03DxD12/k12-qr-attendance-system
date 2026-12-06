from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import (
    admin,
    auth,
    classroom_attendance,
    corrections,
    gate_attendance,
    notifications,
    parent,
    qr,
    reports,
    schedules,
    school,
)
from app.core.config import get_settings

settings = get_settings()

app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(admin.router)
app.include_router(school.router)
app.include_router(qr.router)
app.include_router(schedules.router)
app.include_router(gate_attendance.router)
app.include_router(classroom_attendance.router)
app.include_router(corrections.router)
app.include_router(reports.router)
app.include_router(notifications.router)
app.include_router(parent.router)


@app.get("/api/v1/health", tags=["Health"])
def health_check() -> dict[str, str]:
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "timezone": settings.TIMEZONE,
    }
