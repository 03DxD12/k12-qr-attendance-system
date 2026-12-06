# Database & Operations Documentation

## Core Design Principles
1. **Strict Separation of Attendance Operations**:
   - `attendance_events` + `daily_attendance_summaries`: Tracks official school entrance/exit (`TIME_IN`, `TIME_OUT`, `TEMP_OUT`, `RE_ENTRY`) and calculated daily statuses (`PRESENT`, `LATE`, `ABSENT`, `EXCUSED`, `HALF_DAY`, `EARLY_DEPARTURE`, `INCOMPLETE`, `PENDING_VERIFICATION`).
   - `attendance_sessions` + `classroom_attendance_records`: Tracks per-subject teacher-opened classroom sessions. School gate Time-In never auto-marks classroom attendance.
2. **QR Credential Security**:
   - `student_qr_codes` stores `qr_token_hash` (SHA-256 of 32-byte random token) for fast scan lookup and `qr_token_encrypted` (authenticated encryption) for authorized ID rendering.
   - Replacing or revoking a QR immediately sets prior records to `REPLACED` or `REVOKED`.
3. **Immutability & Auditability**:
   - `audit_logs` records `actor_user_id`, `action`, `entity_type`, `entity_id`, `old_value_json`, `new_value_json`, `reason`, and `created_at` for all user approvals, manual attendance overrides, correction approvals, and QR lifecycle changes.
4. **Offline Sync Idempotency**:
   - `attendance_events.client_event_id` has a `UNIQUE` constraint so retried offline sync batches never duplicate events.

## 22 Relational Tables
- **Identity & Access**: `users`, `students`, `teachers`, `parents_guardians`, `student_guardians`, `authorized_devices`
- **School Structure**: `school_years`, `grade_levels`, `sections`, `subjects`, `enrollments`, `teacher_assignments`
- **Schedules & Policies**: `attendance_policies`, `schedules`
- **QR & Attendance**: `student_qr_codes`, `attendance_events`, `daily_attendance_summaries`, `attendance_sessions`, `classroom_attendance_records`, `correction_requests`
- **System & Compliance**: `notifications`, `audit_logs`, `system_settings`

