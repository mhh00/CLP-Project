from werkzeug.security import generate_password_hash
from sqlalchemy import text

from extensions import db
from models import (
    Role,
    Permission,
    User,
    AuditLogArchive
)


ROLES = {
    "Employee": "Standard employee who submits and tracks support tickets.",
    "IT Support": "IT support staff who manage and resolve support tickets.",
    "Administrator": "IT support staff with full system administration access."
}


PERMISSIONS = {
    "tickets.create": "Create support tickets.",
    "tickets.view_own": "View tickets created by the current user.",
    "tickets.view_assigned": "View tickets assigned to the current agent.",
    "tickets.view_all": "View all support tickets.",
    "tickets.update": "Update ticket information and status.",
    "tickets.assign": "Assign tickets to IT support staff, including administrators.",
    "comments.create": "Add comments to support tickets.",
    "attachments.upload": "Upload files to support tickets.",
    "users.manage": "Create, update, and disable user accounts.",
    "roles.manage": "Manage roles and permissions.",
    "audit.view": "View system audit logs.",
    "ai.view": "View AI severity predictions."
}


def initialize_database():

    db.create_all()

    # Keep older databases compatible with the current schema.
    audit_log_columns = {
        column["name"]
        for column in db.inspect(db.engine).get_columns("audit_logs")
    }

    user_columns = {
        column["name"]
        for column in db.inspect(db.engine).get_columns("users")
    }

    login_attempt_columns = {
        column["name"]
        for column in db.inspect(db.engine).get_columns("login_attempts")
    }

    with db.engine.begin() as connection:

        # Upgrade existing login-attempt tables for progressive lockout delays.
        if "lockout_level" not in login_attempt_columns:
            connection.execute(
                text(
                    "ALTER TABLE login_attempts "
                    "ADD COLUMN lockout_level INTEGER NOT NULL DEFAULT 0"
                )
            )
            print("[OK] Added lockout_level column to login_attempts.")

        if "blocked_request_count" not in login_attempt_columns:
            connection.execute(
                text(
                    "ALTER TABLE login_attempts "
                    "ADD COLUMN blocked_request_count INTEGER NOT NULL DEFAULT 0"
                )
            )
            print("[OK] Added blocked_request_count column to login_attempts.")

        if "blocked_audit_start_count" not in login_attempt_columns:
            connection.execute(
                text(
                    "ALTER TABLE login_attempts "
                    "ADD COLUMN blocked_audit_start_count INTEGER NOT NULL DEFAULT 0"
                )
            )
            print("[OK] Added blocked_audit_start_count column to login_attempts.")

        if "blocked_audit_log_id" not in login_attempt_columns:
            connection.execute(
                text(
                    "ALTER TABLE login_attempts "
                    "ADD COLUMN blocked_audit_log_id INTEGER"
                )
            )
            print("[OK] Added blocked_audit_log_id column to login_attempts.")

        if "last_blocked_at" not in login_attempt_columns:
            connection.execute(
                text(
                    "ALTER TABLE login_attempts "
                    "ADD COLUMN last_blocked_at INTEGER"
                )
            )
            print("[OK] Added last_blocked_at column to login_attempts.")

        if "last_block_audit_at" not in login_attempt_columns:
            connection.execute(
                text(
                    "ALTER TABLE login_attempts "
                    "ADD COLUMN last_block_audit_at INTEGER"
                )
            )
            print("[OK] Added last_block_audit_at column to login_attempts.")

        # Older versions stored office number and office name separately.
        # Keep the existing office information by folding an old office
        # number into the unified office field when needed.
        if (
            "office_number" in user_columns
            and "office_name" in user_columns
        ):
            connection.execute(
                text(
                    "UPDATE users "
                    "SET office_name = "
                    "CASE "
                        "WHEN office_number IS NULL "
                        "OR TRIM(office_number) = '' "
                        "THEN office_name "
                        "WHEN office_name IS NULL "
                        "OR TRIM(office_name) = '' "
                        "THEN office_number "
                        "WHEN TRIM(office_number) = TRIM(office_name) "
                        "THEN office_name "
                        "ELSE office_number || ' — ' || office_name "
                    "END "
                    "WHERE office_number IS NOT NULL"
                )
            )

        if "phone_number" not in user_columns:
            connection.execute(
                text(
                    "ALTER TABLE users "
                    "ADD COLUMN phone_number VARCHAR(30)"
                )
            )
            print("[OK] Added phone_number column to users.")

        if "username_snapshot" not in audit_log_columns:
            connection.execute(
                text(
                    "ALTER TABLE audit_logs "
                    "ADD COLUMN username_snapshot VARCHAR(50)"
                )
            )
            print("[OK] Added username_snapshot column to audit_logs.")

        if "role_snapshot" not in audit_log_columns:
            connection.execute(
                text(
                    "ALTER TABLE audit_logs "
                    "ADD COLUMN role_snapshot VARCHAR(50)"
                )
            )
            print("[OK] Added role_snapshot column to audit_logs.")

        connection.execute(
            text(
                "UPDATE audit_logs "
                "SET username_snapshot = ("
                    "SELECT username FROM users WHERE users.id = audit_logs.user_id"
                ") "
                "WHERE username_snapshot IS NULL "
                "AND user_id IS NOT NULL"
            )
        )

        connection.execute(
            text(
                "UPDATE audit_logs "
                "SET role_snapshot = ("
                    "SELECT roles.name "
                    "FROM users "
                    "JOIN roles ON roles.id = users.role_id "
                    "WHERE users.id = audit_logs.user_id"
                ") "
                "WHERE role_snapshot IS NULL "
                "AND user_id IS NOT NULL"
            )
        )

    AuditLogArchive.__table__.create(
        bind=db.engine,
        checkfirst=True
    )


    # -----------------------------------------------------
    # CREATE ROLES
    # -----------------------------------------------------

    roles = {}

    for name, description in ROLES.items():

        role = db.session.execute(
            db.select(Role).where(
                Role.name == name
            )
        ).scalar_one_or_none()


        if role is None:

            role = Role(
                name=name,
                description=description
            )

            db.session.add(role)


        roles[name] = role


    db.session.flush()


    # -----------------------------------------------------
    # CREATE PERMISSIONS
    # -----------------------------------------------------

    permissions = {}

    for name, description in PERMISSIONS.items():

        permission = db.session.execute(
            db.select(Permission).where(
                Permission.name == name
            )
        ).scalar_one_or_none()


        if permission is None:

            permission = Permission(
                name=name,
                description=description
            )

            db.session.add(permission)


        permissions[name] = permission


    db.session.flush()


    # -----------------------------------------------------
    # EMPLOYEE PERMISSIONS
    # -----------------------------------------------------

    roles["Employee"].permissions = [
        permissions["tickets.create"],
        permissions["tickets.view_own"],
        permissions["comments.create"],
        permissions["attachments.upload"]
    ]


    # -----------------------------------------------------
    # IT SUPPORT PERMISSIONS
    # -----------------------------------------------------

    roles["IT Support"].permissions = [
        permissions["tickets.view_assigned"],
        permissions["tickets.view_all"],
        permissions["tickets.update"],
        permissions["tickets.assign"],
        permissions["comments.create"],
        permissions["attachments.upload"],
        permissions["ai.view"]
    ]


    # -----------------------------------------------------
    # ADMINISTRATOR PERMISSIONS
    # -----------------------------------------------------

    roles["Administrator"].permissions = list(
        permissions.values()
    )


    # -----------------------------------------------------
    # CREATE DEFAULT ADMIN WHEN THE DATABASE HAS NO USERS
    # -----------------------------------------------------

    has_users = db.session.execute(
        db.select(User.id).limit(1)
    ).first() is not None


    if not has_users:

        admin = User(
            username="admin",
            email="admin@localhost",
            password_hash=generate_password_hash(
                "admin"
            ),
            role=roles["Administrator"],
            is_active=True
        )

        db.session.add(admin)


    db.session.commit()


    if not has_users:

        print("Database contained no users.")
        print("Default administrator created: admin / admin")
    else:

        print("Database checked successfully.")


if __name__ == "__main__":

    from app import app

    with app.app_context():

        initialize_database()
