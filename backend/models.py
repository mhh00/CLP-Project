from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    String,
    Text,
    DateTime,
    ForeignKey,
    Integer,
    Float,
    LargeBinary,
    UniqueConstraint
)

from sqlalchemy.orm import (
    Mapped,
    mapped_column,
    relationship
)

from extensions import db


# =========================================================
# ROLE <-> PERMISSION ASSOCIATION TABLE
# =========================================================

role_permissions = db.Table(
    "role_permissions",

    db.Column(
        "role_id",
        ForeignKey("roles.id"),
        primary_key=True
    ),

    db.Column(
        "permission_id",
        ForeignKey("permissions.id"),
        primary_key=True
    )
)


# =========================================================
# ROLE
# =========================================================

class Role(db.Model):

    __tablename__ = "roles"

    id: Mapped[int] = mapped_column(
        primary_key=True
    )

    name: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    users: Mapped[list["User"]] = relationship(
        "User",
        back_populates="role"
    )

    permissions: Mapped[list["Permission"]] = relationship(
        "Permission",
        secondary=role_permissions,
        back_populates="roles"
    )


# =========================================================
# PERMISSION
# =========================================================

class Permission(db.Model):

    __tablename__ = "permissions"

    id: Mapped[int] = mapped_column(
        primary_key=True
    )

    name: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        nullable=False
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    roles: Mapped[list["Role"]] = relationship(
        "Role",
        secondary=role_permissions,
        back_populates="permissions"
    )


# =========================================================
# LOGIN RATE LIMITING / LOCKOUT
# =========================================================

class LoginAttempt(db.Model):

    __tablename__ = "login_attempts"

    id: Mapped[int] = mapped_column(
        primary_key=True
    )

    # "account" tracks a canonical user or normalized unknown identifier;
    # "ip" tracks failed attempts from the source address.
    scope: Mapped[str] = mapped_column(
        String(16),
        nullable=False
    )

    # HMAC of the key, rather than storing the submitted identifier/IP.
    key_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False
    )

    failure_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False
    )

    # Number of lockouts previously imposed for this account/IP key.
    # It survives successful logins and lockout expiry to support escalation.
    lockout_level: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False
    )

    # Blocked requests are counted on the existing bucket and summarized into
    # audit events periodically, instead of creating one audit row per request.
    blocked_request_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False
    )

    # Total counter at the start of the current aggregate audit event.
    blocked_audit_start_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False
    )

    last_blocked_at: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True
    )

    last_block_audit_at: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True
    )

    # Audit row whose details are updated during the current summary interval.
    blocked_audit_log_id: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True
    )

    # Unix timestamps avoid SQLite's timezone-naive DateTime behavior.
    window_started_at: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    locked_until: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True
    )

    last_attempt_at: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        index=True
    )

    __table_args__ = (
        UniqueConstraint(
            "scope",
            "key_hash",
            name="uq_login_attempt_scope_key"
        ),
    )


# =========================================================
# USER
# =========================================================

class User(db.Model):

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(
        primary_key=True
    )

    username: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False
    )

    email: Mapped[str] = mapped_column(
        String(120),
        unique=True,
        nullable=False
    )

    password_hash: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    role_id: Mapped[int] = mapped_column(
        ForeignKey("roles.id"),
        nullable=False
    )

    is_active: Mapped[bool] = mapped_column(
        default=True,
        nullable=False
    )

    session_version: Mapped[int] = mapped_column(
        default=0,
        nullable=False
    )

    office_name: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True
    )

    office_location: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True
    )

    phone_number: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    role: Mapped["Role"] = relationship(
        "Role",
        back_populates="users"
    )

    created_tickets: Mapped[list["Ticket"]] = relationship(
        "Ticket",
        foreign_keys="Ticket.user_id",
        back_populates="creator"
    )

    assigned_tickets: Mapped[list["Ticket"]] = relationship(
        "Ticket",
        foreign_keys="Ticket.assigned_agent_id",
        back_populates="assigned_agent"
    )

    comments: Mapped[list["Comment"]] = relationship(
        "Comment",
        back_populates="user"
    )

    ticket_history: Mapped[list["TicketHistory"]] = relationship(
        "TicketHistory",
        back_populates="user"
    )

    audit_logs: Mapped[list["AuditLog"]] = relationship(
        "AuditLog",
        back_populates="user"
    )


# =========================================================
# TICKET
# =========================================================

class Ticket(db.Model):

    __tablename__ = "tickets"

    id: Mapped[int] = mapped_column(
        primary_key=True
    )

    ticket_number: Mapped[str] = mapped_column(
        String(20),
        unique=True,
        nullable=False
    )

    title: Mapped[str] = mapped_column(
        String(150),
        nullable=False
    )

    description: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    category: Mapped[str] = mapped_column(
        String(50),
        nullable=False
    )

    priority: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="Medium"
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="Open"
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False
    )

    assigned_agent_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"),
        nullable=True
    )

    sla_deadline: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    first_response_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    creator: Mapped["User"] = relationship(
        "User",
        foreign_keys=[user_id],
        back_populates="created_tickets"
    )

    assigned_agent: Mapped["User | None"] = relationship(
        "User",
        foreign_keys=[assigned_agent_id],
        back_populates="assigned_tickets"
    )

    comments: Mapped[list["Comment"]] = relationship(
        "Comment",
        back_populates="ticket",
        cascade="all, delete-orphan"
    )

    attachments: Mapped[list["Attachment"]] = relationship(
        "Attachment",
        back_populates="ticket",
        cascade="all, delete-orphan"
    )

    history: Mapped[list["TicketHistory"]] = relationship(
        "TicketHistory",
        back_populates="ticket",
        cascade="all, delete-orphan"
    )

    ai_predictions: Mapped[list["AIPrediction"]] = relationship(
        "AIPrediction",
        back_populates="ticket",
        cascade="all, delete-orphan"
    )


# =========================================================
# COMMENT
# =========================================================

class Comment(db.Model):

    __tablename__ = "comments"

    id: Mapped[int] = mapped_column(
        primary_key=True
    )

    ticket_id: Mapped[int] = mapped_column(
        ForeignKey("tickets.id"),
        nullable=False
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False
    )

    message: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    ticket: Mapped["Ticket"] = relationship(
        "Ticket",
        back_populates="comments"
    )

    user: Mapped["User"] = relationship(
        "User",
        back_populates="comments"
    )


# =========================================================
# ATTACHMENT
# =========================================================

class Attachment(db.Model):

    __tablename__ = "attachments"

    id: Mapped[int] = mapped_column(
        primary_key=True
    )

    ticket_id: Mapped[int] = mapped_column(
        ForeignKey("tickets.id"),
        nullable=False
    )

    original_filename: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    stored_filename: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    mime_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    file_size: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    file_data: Mapped[bytes | None] = mapped_column(
        LargeBinary,
        nullable=True
    )

    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    ticket: Mapped["Ticket"] = relationship(
        "Ticket",
        back_populates="attachments"
    )


# =========================================================
# TICKET HISTORY
# =========================================================

class TicketHistory(db.Model):

    __tablename__ = "ticket_history"

    id: Mapped[int] = mapped_column(
        primary_key=True
    )

    ticket_id: Mapped[int] = mapped_column(
        ForeignKey("tickets.id"),
        nullable=False
    )

    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"),
        nullable=True
    )

    action: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    old_value: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    new_value: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    ticket: Mapped["Ticket"] = relationship(
        "Ticket",
        back_populates="history"
    )

    user: Mapped["User | None"] = relationship(
        "User",
        back_populates="ticket_history"
    )


# =========================================================
# AUDIT LOG
# =========================================================

class AuditLog(db.Model):

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(
        primary_key=True
    )

    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"),
        nullable=True
    )

    username_snapshot: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True
    )

    role_snapshot: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True
    )

    action: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    details: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    ip_address: Mapped[str | None] = mapped_column(
        String(45),
        nullable=True
    )

    user_agent: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    user: Mapped["User | None"] = relationship(
        "User",
        back_populates="audit_logs"
    )



# =========================================================
# ARCHIVED AUDIT LOG
# =========================================================

class AuditLogArchive(db.Model):

    __tablename__ = "audit_logs_archive"

    id: Mapped[int] = mapped_column(
        primary_key=True
    )

    user_id: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True
    )

    username: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True
    )

    role: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True
    )

    action: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    details: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    ip_address: Mapped[str | None] = mapped_column(
        String(45),
        nullable=True
    )

    user_agent: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False
    )

    archived_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )


# =========================================================
# AI PREDICTION
# =========================================================

class AIPrediction(db.Model):

    __tablename__ = "ai_predictions"

    id: Mapped[int] = mapped_column(
        primary_key=True
    )

    ticket_id: Mapped[int] = mapped_column(
        ForeignKey("tickets.id"),
        nullable=False
    )

    predicted_severity: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    confidence_score: Mapped[float | None] = mapped_column(
        Float,
        nullable=True
    )

    model_version: Mapped[str] = mapped_column(
        String(50),
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    ticket: Mapped["Ticket"] = relationship(
        "Ticket",
        back_populates="ai_predictions"
    )