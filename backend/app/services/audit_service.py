import json
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.system import AuditLog


def log_audit(
    db: Session,
    *,
    actor_user_id: Optional[int],
    action: str,
    entity_type: str,
    entity_id: Optional[str | int] = None,
    old_value: Optional[Any] = None,
    new_value: Optional[Any] = None,
    reason: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> AuditLog:
    entry = AuditLog(
        actor_user_id=actor_user_id,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        old_value_json=json.dumps(old_value, default=str) if old_value is not None else None,
        new_value_json=json.dumps(new_value, default=str) if new_value is not None else None,
        reason=reason,
        ip_address=ip_address,
    )
    db.add(entry)
    return entry

