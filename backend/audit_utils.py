from datetime import datetime, timezone

from flask import request

from extensions import db
from models import AuditLog


def create_audit_log(user, action, details):
    """Add a security/accountability event to the audit log."""

    audit_log = AuditLog(
        user_id=user.id if user is not None else None,
        action=action,
        details=details,
        ip_address=request.remote_addr,
        user_agent=request.headers.get("User-Agent"),
        created_at=datetime.now(timezone.utc)
    )

    db.session.add(audit_log)
    return audit_log
