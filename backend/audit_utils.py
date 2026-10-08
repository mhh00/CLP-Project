from datetime import datetime, timedelta, timezone

from flask import request

from extensions import db
from models import AuditLog, AuditLogArchive


def create_audit_log(user, action, details):
    """Add a security/accountability event to the audit log."""

    audit_log = AuditLog(
        user_id=user.id if user is not None else None,
        username_snapshot=(
            user.username
            if user is not None
            else None
        ),
        role_snapshot=(
            user.role.name
            if user is not None and user.role is not None
            else None
        ),
        action=action,
        details=details,
        ip_address=request.remote_addr,
        user_agent=request.headers.get("User-Agent"),
        created_at=datetime.now(timezone.utc)
    )

    db.session.add(audit_log)
    return audit_log


def ensure_audit_archive_table():
    """Create the archive table on demand for existing databases."""
    AuditLogArchive.__table__.create(
        bind=db.engine,
        checkfirst=True
    )


def archive_old_audit_logs(retention_days=90):
    """Move audit logs older than the retention period into the archive table."""

    ensure_audit_archive_table()

    cutoff = (
        datetime.now(timezone.utc) -
        timedelta(days=retention_days)
    )

    old_logs = db.session.scalars(
        db.select(AuditLog)
        .where(
            AuditLog.created_at < cutoff
        )
        .order_by(
            AuditLog.id.asc()
        )
    ).all()

    archived_count = 0

    for log in old_logs:

        existing_archive = db.session.get(
            AuditLogArchive,
            log.id
        )

        if existing_archive is None:

            username = (
                log.username_snapshot
                or (
                    log.user.username
                    if log.user
                    else None
                )
            )

            role = (
                log.role_snapshot
                or (
                    log.user.role.name
                    if log.user and log.user.role
                    else None
                )
            )

            db.session.add(
                AuditLogArchive(
                    id=log.id,
                    user_id=log.user_id,
                    username=username,
                    role=role,
                    action=log.action,
                    details=log.details,
                    ip_address=log.ip_address,
                    user_agent=log.user_agent,
                    created_at=log.created_at,
                    archived_at=datetime.now(timezone.utc)
                )
            )

        db.session.delete(log)
        archived_count += 1

    return archived_count
