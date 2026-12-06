from enum import Enum


class UserRole(str, Enum):
    SUPER_ADMIN = "SUPER_ADMIN"
    SCHOOL_ADMIN = "SCHOOL_ADMIN"
    TEACHER = "TEACHER"
    ATTENDANCE_PERSONNEL = "ATTENDANCE_PERSONNEL"
    STUDENT = "STUDENT"
    PARENT_GUARDIAN = "PARENT_GUARDIAN"


class AccountStatus(str, Enum):
    PENDING = "PENDING"
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"
    REJECTED = "REJECTED"


class VerificationStatus(str, Enum):
    PENDING = "PENDING"
    VERIFIED = "VERIFIED"
    REJECTED = "REJECTED"


class EnrollmentStatus(str, Enum):
    ACTIVE = "ACTIVE"
    TRANSFERRED = "TRANSFERRED"
    COMPLETED = "COMPLETED"


class QRStatus(str, Enum):
    ACTIVE = "ACTIVE"
    REVOKED = "REVOKED"
    REPLACED = "REPLACED"


class GateEventType(str, Enum):
    TIME_IN = "TIME_IN"
    TIME_OUT = "TIME_OUT"
    TEMP_OUT = "TEMP_OUT"
    RE_ENTRY = "RE_ENTRY"


class SyncStatus(str, Enum):
    SYNCED = "SYNCED"
    PENDING_SYNC = "PENDING_SYNC"
    CONFLICT = "CONFLICT"


class AttendanceStatus(str, Enum):
    PRESENT = "PRESENT"
    LATE = "LATE"
    ABSENT = "ABSENT"
    EXCUSED = "EXCUSED"
    HALF_DAY = "HALF_DAY"
    EARLY_DEPARTURE = "EARLY_DEPARTURE"
    INCOMPLETE = "INCOMPLETE"
    PENDING_VERIFICATION = "PENDING_VERIFICATION"


class SessionStatus(str, Enum):
    OPEN = "OPEN"
    CLOSED = "CLOSED"


class CorrectionTargetType(str, Enum):
    DAILY_SUMMARY = "DAILY_SUMMARY"
    CLASSROOM_RECORD = "CLASSROOM_RECORD"


class CorrectionStatus(str, Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class DeliveryStatus(str, Enum):
    PENDING = "PENDING"
    SENT = "SENT"
    FAILED = "FAILED"
    READ = "READ"


class DeviceStatus(str, Enum):
    ACTIVE = "ACTIVE"
    REVOKED = "REVOKED"


class SchoolShift(str, Enum):
    MORNING = "MORNING"
    AFTERNOON = "AFTERNOON"
    WHOLE_DAY = "WHOLE_DAY"


class SpecialScheduleType(str, Enum):
    REGULAR = "REGULAR"
    SPECIAL = "SPECIAL"
    EXAM = "EXAM"
    ACTIVITY = "ACTIVITY"
    HOLIDAY = "HOLIDAY"
    SUSPENSION = "SUSPENSION"
    HALF_DAY = "HALF_DAY"

