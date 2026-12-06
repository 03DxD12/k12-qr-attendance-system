# K-12 QR-Based Student Attendance Management System

A complete, modular, role-based K-12 (Grade 1–12) school attendance platform supporting **Daily School Gate Attendance** (Time-In, Time-Out, Temporary Departure, Re-entry) and **Classroom Subject Attendance** as independent operations sharing a unified relational database.

## Architecture
- **Frontend**: Vue 3 + TypeScript + Vite + Tailwind CSS + Pinia + Vue Router + `html5-qrcode` + Chart.js
- **Backend**: Python 3.11 + FastAPI + SQLAlchemy 2.x + Alembic + Argon2id (`pwdlib[argon2]`) + `qrcode` + `reportlab` + `openpyxl`
- **Database**: PostgreSQL (production via `DATABASE_URL`) / SQLite (`PRAGMA foreign_keys=ON` for local dev & testing)
- **Timezone**: Configurable via `TIMEZONE` (default: `Asia/Manila`)

---

## Quick Start (Local Development)

### 1. Backend Setup
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe -m app.core.seed
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```
API docs available at `http://127.0.0.1:8000/api/docs`.

### 2. Frontend Setup
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

### 3. Demonstration Accounts (Development Seeder Only)
| Role | Username | Password |
| :--- | :--- | :--- |
| Super Admin | `admin` | `AdminPass123!` |
| Teacher / Adviser | `teacher_demo` | `TeacherPass123!` |
| Gate Personnel | `gate_demo` | `GatePass123!` |
| Student | `student_demo` | `StudentPass123!` |
| Parent / Guardian | `parent_demo` | `ParentPass123!` |

> **Security Note**: Change or remove all demonstration accounts and set a strong `SECRET_KEY` before production deployment.

---

## Automated Testing
```powershell
cd backend
.\.venv\Scripts\pytest.exe -v
```
```powershell
cd frontend
npm run build
```

---

## Production Deployment Checklist
1. Provision **PostgreSQL** and set `DATABASE_URL=postgresql+psycopg://user:pass@host:5432/attendance_db`.
2. Set `ENVIRONMENT=production`, `COOKIE_SECURE=true`, `SECRET_KEY=<64-char-random-secret>`, and `CORS_ORIGINS=https://attend.yourschool.edu.ph`.
3. Run `alembic upgrade head`.
4. Provision the initial Super Admin securely (do not run the demo seeder in production).
5. Serve behind an **HTTPS** reverse proxy (Nginx / Caddy / Cloudflare) so camera QR scanning (`html5-qrcode`) and `Secure` HTTP-only cookies work on mobile and desktop browsers.
6. Schedule automated encrypted PostgreSQL backups (`pg_dump`) and enforce data retention policies aligned with **RA 10173 (Data Privacy Act of 2012)**.

