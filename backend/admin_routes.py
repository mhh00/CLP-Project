import hashlib
import hmac
from datetime import datetime, timedelta, timezone

from flask import Blueprint, Response, current_app, jsonify, request

from sqlalchemy import func, or_

from werkzeug.security import check_password_hash, generate_password_hash

from extensions import db, limiter
from models import User, Role, Ticket, AuditLog, LoginAttempt

from auth import get_user_from_session, is_admin_reauthenticated
from audit_utils import create_audit_log, archive_old_audit_logs


admin_bp = Blueprint(
    "admin",
    __name__,
    url_prefix="/api/admin"
)


# =========================================================
# ADMIN ACCESS CHECK
# =========================================================

def get_admin_user():

    user = get_user_from_session()


    if user is None:
        return None


    if user.role is None:
        return None


    if user.role.name != "Administrator":
        return None


    permissions = {
        permission.name
        for permission in user.role.permissions
    }


    if "users.manage" not in permissions:
        return None


    return user


def get_sensitive_admin_user():

    user = get_admin_user()


    if user is None:
        return None


    if not is_admin_reauthenticated(user):
        return None


    return user


# =========================================================
# USER SERIALIZATION
# =========================================================

def serialize_user(
    user
):

    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "role": (
            user.role.name
            if user.role
            else "Unknown"
        ),
        "isActive": user.is_active,
        "office": user.office_name,
        "officeLocation": user.office_location,
        "phoneNumber": user.phone_number,
        "createdAt": (
            user.created_at.isoformat()
            if user.created_at
            else None
        )
    }


# =========================================================
# VALIDATION HELPERS
# =========================================================

ALLOWED_ROLES = {
    "Employee",
    "IT Support",
    "Administrator"
}


def get_request_data():

    data = request.get_json(
        silent=True
    )


    if not isinstance(data, dict):

        return None, (
            jsonify({
                "success": False,
                "message": "Invalid request."
            }),
            400
        )


    return data, None


def clean_optional_text(
    value,
    maximum_length
):

    if value is None:
        return None


    value = str(
        value
    ).strip()


    if not value:
        return None


    return value[:maximum_length]


def require_admin_action_password(
    admin,
    data
):

    password = str(
        data.get(
            "adminPassword",
            ""
        )
    )


    if not password:

        return jsonify({
            "success": False,
            "code": "ADMIN_ACTION_PASSWORD_REQUIRED",
            "message": "Administrator password is required for this action."
        }), 401


    if not check_password_hash(
        admin.password_hash,
        password
    ):

        create_audit_log(
            admin,
            "Admin Action Authentication Failed",
            "Administrator password verification failed for a user-management action."
        )

        db.session.commit()

        return jsonify({
            "success": False,
            "code": "ADMIN_ACTION_PASSWORD_INVALID",
            "message": "Administrator password is incorrect."
        }), 401


    return None, None


# =========================================================
# ADMIN DASHBOARD STATISTICS
# =========================================================

@admin_bp.route(
    "/dashboard",
    methods=["GET"]
)
@limiter.limit("60 per minute", override_defaults=False)
def dashboard_stats():

    user = get_admin_user()


    if user is None:

        return jsonify({
            "success": False,
            "message": "Administrator access required."
        }), 403


    employee_role = db.session.scalar(
        db.select(Role).where(
            Role.name == "Employee"
        )
    )


    support_role = db.session.scalar(
        db.select(Role).where(
            Role.name == "IT Support"
        )
    )


    administrator_role = db.session.scalar(
        db.select(Role).where(
            Role.name == "Administrator"
        )
    )


    total_users = db.session.scalar(
        db.select(
            func.count(User.id)
        )
    ) or 0


    employee_count = 0

    if employee_role is not None:

        employee_count = db.session.scalar(
            db.select(
                func.count(User.id)
            ).where(
                User.role_id == employee_role.id
            )
        ) or 0


    support_count = 0

    if support_role is not None:

        support_count = db.session.scalar(
            db.select(
                func.count(User.id)
            ).where(
                User.role_id == support_role.id
            )
        ) or 0


    administrator_count = 0

    if administrator_role is not None:

        administrator_count = db.session.scalar(
            db.select(
                func.count(User.id)
            ).where(
                User.role_id == administrator_role.id
            )
        ) or 0


    total_tickets = db.session.scalar(
        db.select(
            func.count(Ticket.id)
        )
    ) or 0


    open_tickets = db.session.scalar(
        db.select(
            func.count(Ticket.id)
        ).where(
            Ticket.status == "Open"
        )
    ) or 0


    in_progress_tickets = db.session.scalar(
        db.select(
            func.count(Ticket.id)
        ).where(
            Ticket.status == "In Progress"
        )
    ) or 0


    resolved_tickets = db.session.scalar(
        db.select(
            func.count(Ticket.id)
        ).where(
            Ticket.status.in_(["Closed", "Resolved"])
        )
    ) or 0


    return jsonify({
        "success": True,

        "users": {
            "total": total_users,
            "employees": employee_count,
            "support": support_count,
            "administrators": administrator_count
        },

        "tickets": {
            "total": total_tickets,
            "open": open_tickets,
            "inProgress": in_progress_tickets,
            "resolved": resolved_tickets
        }
    }), 200


# =========================================================
# LIST USERS
# =========================================================

@admin_bp.route(
    "/users",
    methods=["GET"]
)
def list_users():

    admin = get_sensitive_admin_user()


    if admin is None:

        return jsonify({
            "success": False,
            "message": "Administrator access required."
        }), 403


    users = db.session.scalars(
        db.select(User)
        .order_by(
            User.username.asc()
        )
    ).all()


    return jsonify({
        "success": True,
        "users": [
            serialize_user(user)
            for user in users
        ]
    }), 200


# =========================================================
# CREATE USER
# =========================================================

@admin_bp.route(
    "/users",
    methods=["POST"]
)
@limiter.limit("10 per minute", override_defaults=False)
def create_user():

    admin = get_admin_user()


    if admin is None:

        return jsonify({
            "success": False,
            "message": "Administrator access required."
        }), 403


    data, error = get_request_data()

    if error is not None:
        return error


    password_error, password_error_status = require_admin_action_password(
        admin,
        data
    )


    if password_error is not None:

        return password_error, password_error_status


    username = str(
        data.get("username", "")
    ).strip()


    email = str(
        data.get("email", "")
    ).strip()


    password = str(
        data.get("password", "")
    )


    role_name = str(
        data.get("role", "")
    ).strip()


    if not username or not email or not password:

        return jsonify({
            "success": False,
            "message": "Username, email and password are required."
        }), 400


    if len(username) > 50:

        return jsonify({
            "success": False,
            "message": "Username cannot exceed 50 characters."
        }), 400


    if len(email) > 120 or "@" not in email:

        return jsonify({
            "success": False,
            "message": "Enter a valid email address."
        }), 400


    if len(password) < 8:

        return jsonify({
            "success": False,
            "message": "Password must contain at least 8 characters."
        }), 400


    if role_name not in ALLOWED_ROLES:

        return jsonify({
            "success": False,
            "message": "Invalid role selected."
        }), 400


    existing_username = db.session.scalar(
        db.select(User).where(
            User.username == username
        )
    )


    if existing_username is not None:

        return jsonify({
            "success": False,
            "message": "Username is already in use."
        }), 409


    existing_email = db.session.scalar(
        db.select(User).where(
            User.email == email
        )
    )


    if existing_email is not None:

        return jsonify({
            "success": False,
            "message": "Email is already in use."
        }), 409


    role = db.session.scalar(
        db.select(Role).where(
            Role.name == role_name
        )
    )


    if role is None:

        return jsonify({
            "success": False,
            "message": "Selected role does not exist."
        }), 400


    user = User(
        username=username,
        email=email,
        password_hash=generate_password_hash(
            password
        ),
        role_id=role.id,
        is_active=True,
        office_name=clean_optional_text(
            data.get("office"),
            100
        ),
        office_location=clean_optional_text(
            data.get("officeLocation"),
            100
        ),
        phone_number=clean_optional_text(
            data.get("phoneNumber"),
            30
        )
    )


    db.session.add(
        user
    )


    db.session.flush()


    create_audit_log(
        admin,
        "User Created",
        (
            f"Created user '{user.username}' "
            f"with role '{role.name}'."
        )
    )


    db.session.commit()


    return jsonify({
        "success": True,
        "message": "User created successfully.",
        "user": serialize_user(user)
    }), 201


# =========================================================
# UPDATE USER
# =========================================================

@admin_bp.route(
    "/users/<int:user_id>",
    methods=["PATCH"]
)
def update_user(
    user_id
):

    admin = get_admin_user()


    if admin is None:

        return jsonify({
            "success": False,
            "message": "Administrator access required."
        }), 403


    user = db.session.get(
        User,
        user_id
    )


    if user is None:

        return jsonify({
            "success": False,
            "message": "User not found."
        }), 404


    data, error = get_request_data()

    if error is not None:
        return error


    password_error, password_error_status = require_admin_action_password(
        admin,
        data
    )


    if password_error is not None:

        return password_error, password_error_status


    changes = []


    if "username" in data:

        username = str(
            data.get("username", "")
        ).strip()


        if not username:

            return jsonify({
                "success": False,
                "message": "Username cannot be empty."
            }), 400


        if len(username) > 50:

            return jsonify({
                "success": False,
                "message": "Username cannot exceed 50 characters."
            }), 400


        duplicate = db.session.scalar(
            db.select(User).where(
                User.username == username,
                User.id != user.id
            )
        )


        if duplicate is not None:

            return jsonify({
                "success": False,
                "message": "Username is already in use."
            }), 409


        if username != user.username:

            changes.append(
                f"Username: {user.username} -> {username}"
            )

            user.username = username


    if "email" in data:

        email = str(
            data.get("email", "")
        ).strip()


        if len(email) > 120 or "@" not in email:

            return jsonify({
                "success": False,
                "message": "Enter a valid email address."
            }), 400


        duplicate = db.session.scalar(
            db.select(User).where(
                User.email == email,
                User.id != user.id
            )
        )


        if duplicate is not None:

            return jsonify({
                "success": False,
                "message": "Email is already in use."
            }), 409


        if email != user.email:

            changes.append(
                f"Email: {user.email} -> {email}"
            )

            user.email = email


    if "role" in data:

        role_name = str(
            data.get("role", "")
        ).strip()


        if role_name not in ALLOWED_ROLES:

            return jsonify({
                "success": False,
                "message": "Invalid role selected."
            }), 400


        if user.role is None:

            current_role_name = None

        else:

            current_role_name = user.role.name


        if role_name != current_role_name:

            if (
                user.id == admin.id
                and role_name != "Administrator"
            ):

                return jsonify({
                    "success": False,
                    "message": "You cannot remove your own Administrator role."
                }), 400


            if current_role_name == "Administrator":

                administrator_count = db.session.scalar(
                    db.select(
                        func.count(User.id)
                    ).where(
                        User.role_id == user.role_id
                    )
                ) or 0


                if administrator_count <= 1:

                    return jsonify({
                        "success": False,
                        "message": "The system must keep at least one Administrator account."
                    }), 400


            new_role = db.session.scalar(
                db.select(Role).where(
                    Role.name == role_name
                )
            )


            if new_role is None:

                return jsonify({
                    "success": False,
                    "message": "Selected role does not exist."
                }), 400


            changes.append(
                f"Role: {current_role_name} -> {role_name}"
            )

            user.role_id = new_role.id


    office_fields = [
        (
            "office",
            "office_name",
            100,
            "office"
        ),
        (
            "officeLocation",
            "office_location",
            100,
            "office location"
        ),
        (
            "phoneNumber",
            "phone_number",
            30,
            "phone number"
        )
    ]


    for request_key, model_field, maximum_length, display_name in office_fields:

        if request_key not in data:
            continue


        value = clean_optional_text(
            data.get(request_key),
            maximum_length
        )


        old_value = getattr(
            user,
            model_field
        )


        if value != old_value:

            old_display = (
                old_value
                if old_value is not None
                else "Not set"
            )

            new_display = (
                value
                if value is not None
                else "Not set"
            )

            changes.append(
                f"{display_name.title()}: "
                f"{old_display} -> {new_display}"
            )

            setattr(
                user,
                model_field,
                value
            )


    if not changes:

        return jsonify({
            "success": True,
            "message": "No changes were made.",
            "user": serialize_user(user)
        }), 200


    create_audit_log(
        admin,
        "User Updated",
        (
            f"Updated user '{user.username}': "
            + "; ".join(changes)
        )
    )


    db.session.commit()


    return jsonify({
        "success": True,
        "message": "User updated successfully.",
        "user": serialize_user(user)
    }), 200


# =========================================================
# CHANGE USER STATUS
# =========================================================

@admin_bp.route(
    "/users/<int:user_id>/status",
    methods=["PATCH"]
)
def change_user_status(
    user_id
):

    admin = get_admin_user()


    if admin is None:

        return jsonify({
            "success": False,
            "message": "Administrator access required."
        }), 403


    user = db.session.get(
        User,
        user_id
    )


    if user is None:

        return jsonify({
            "success": False,
            "message": "User not found."
        }), 404


    data, error = get_request_data()

    if error is not None:
        return error


    password_error, password_error_status = require_admin_action_password(
        admin,
        data
    )


    if password_error is not None:

        return password_error, password_error_status


    if "isActive" not in data:

        return jsonify({
            "success": False,
            "message": "Account status is required."
        }), 400


    is_active = data.get(
        "isActive"
    )


    if not isinstance(
        is_active,
        bool
    ):

        return jsonify({
            "success": False,
            "message": "Account status must be true or false."
        }), 400


    if user.id == admin.id and not is_active:

        return jsonify({
            "success": False,
            "message": "You cannot disable your own Administrator account."
        }), 400


    if (
        user.role is not None
        and user.role.name == "Administrator"
        and user.is_active
        and not is_active
    ):

        active_administrators = db.session.scalar(
            db.select(
                func.count(User.id)
            ).where(
                User.role_id == user.role_id,
                User.is_active.is_(True)
            )
        ) or 0


        if active_administrators <= 1:

            return jsonify({
                "success": False,
                "message": "The system must keep at least one active Administrator."
            }), 400


    if user.is_active == is_active:

        return jsonify({
            "success": True,
            "message": "Account status is already set.",
            "user": serialize_user(user)
        }), 200


    old_status = (
        "Active"
        if user.is_active
        else "Disabled"
    )

    new_status = (
        "Active"
        if is_active
        else "Disabled"
    )


    user.is_active = is_active


    create_audit_log(
        admin,
        "User Status Changed",
        (
            f"Changed user '{user.username}' "
            f"status from '{old_status}' "
            f"to '{new_status}'."
        )
    )


    db.session.commit()


    return jsonify({
        "success": True,
        "message": f"User {new_status.lower()} successfully.",
        "user": serialize_user(user)
    }), 200


# =========================================================
# RESET PASSWORD
# =========================================================

@admin_bp.route(
    "/users/<int:user_id>/reset-password",
    methods=["POST"]
)
@limiter.limit("5 per hour", override_defaults=False)
def reset_password(
    user_id
):

    admin = get_admin_user()


    if admin is None:

        return jsonify({
            "success": False,
            "message": "Administrator access required."
        }), 403


    user = db.session.get(
        User,
        user_id
    )


    if user is None:

        return jsonify({
            "success": False,
            "message": "User not found."
        }), 404


    data, error = get_request_data()

    if error is not None:
        return error


    password_error, password_error_status = require_admin_action_password(
        admin,
        data
    )


    if password_error is not None:

        return password_error, password_error_status


    password = str(
        data.get("password", "")
    )


    if len(password) < 8:

        return jsonify({
            "success": False,
            "message": "Password must contain at least 8 characters."
        }), 400


    user.password_hash = generate_password_hash(
        password
    )

    user.session_version += 1


    create_audit_log(
        admin,
        "Password Reset",
        (
            f"Reset password for user "
            f"'{user.username}'."
        )
    )


    db.session.commit()


    return jsonify({
        "success": True,
        "message": "Password reset successfully."
    }), 200



# =========================================================
# LOGIN LOCKOUT MANAGEMENT
# =========================================================

def _login_lockout_account_labels():
    """Map known account lockout hashes back to usernames for administrator review."""
    secret = current_app.config["SECRET_KEY"].encode("utf-8")
    users = db.session.scalars(
        db.select(User)
    ).all()

    labels = {}
    for user in users:
        message = f"account:user:{user.id}".encode("utf-8")
        key_hash = hmac.new(
            secret,
            message,
            hashlib.sha256
        ).hexdigest()
        labels[key_hash] = user.username

    return labels


@admin_bp.route(
    "/login-lockouts",
    methods=["GET"]
)
def list_login_lockouts():
    admin = get_sensitive_admin_user()

    if admin is None:
        return jsonify({
            "success": False,
            "message": "Administrator access required."
        }), 403

    now = int(datetime.now(timezone.utc).timestamp())
    account_labels = _login_lockout_account_labels()
    locked_attempts = db.session.scalars(
        db.select(LoginAttempt)
        .where(
            or_(
                LoginAttempt.locked_until <= 0,
                LoginAttempt.locked_until > now
            )
        )
        .order_by(LoginAttempt.last_attempt_at.desc())
    ).all()

    lockouts = []
    for attempt in locked_attempts:
        if attempt.scope == "account":
            target = account_labels.get(
                attempt.key_hash,
                "Unknown username/email identifier"
            )
            lockout_type = "Account"
        else:
            # The IP itself is intentionally not stored in plaintext.
            target = "Source IP (address not stored in plaintext)"
            lockout_type = "IP address"

        lockouts.append({
            "id": attempt.id,
            "scope": attempt.scope,
            "type": lockout_type,
            "target": target,
            "failureCount": attempt.failure_count,
            "lockoutLevel": attempt.lockout_level,
            "lockedUntil": attempt.locked_until,
            "lastAttemptAt": attempt.last_attempt_at
        })

    return jsonify({
        "success": True,
        "lockouts": lockouts
    }), 200


@admin_bp.route(
    "/login-lockouts/<int:lockout_id>/unlock",
    methods=["POST"]
)
def unlock_login_lockout(lockout_id):
    admin = get_sensitive_admin_user()

    if admin is None:
        return jsonify({
            "success": False,
            "message": "Administrator verification required."
        }), 403

    data, error = get_request_data()
    if error is not None:
        return error

    password_error, password_error_status = require_admin_action_password(
        admin,
        data
    )
    if password_error is not None:
        return password_error, password_error_status

    attempt = db.session.get(
        LoginAttempt,
        lockout_id
    )

    if attempt is None or attempt.locked_until is None:
        return jsonify({
            "success": False,
            "message": "Active login lockout not found."
        }), 404

    scope = attempt.scope
    db.session.delete(attempt)

    create_audit_log(
        admin,
        "Login Lockout Lifted",
        (
            f"Administrator '{admin.username}' lifted a "
            f"{scope} login lockout (record ID {lockout_id})."
        )
    )
    db.session.commit()

    return jsonify({
        "success": True,
        "message": "Login lockout lifted successfully."
    }), 200


# =========================================================
# AUDIT LOG HELPERS
# =========================================================

AUDIT_CATEGORY_ACTIONS = {
    "Authentication": {
        "Login Successful",
        "Login Failed",
        "Login Lockout Triggered",
        "Login Attempts Blocked",
        "Login Lockout Lifted",
        "Logout",
        "Password Changed",
        "Admin Reauthentication Successful",
        "Admin Reauthentication Failed"
    },
    "Tickets": {
        "Ticket Created",
        "Ticket Assignment Changed",
        "Ticket Status Changed",
        "Ticket Priority Changed",
        "AI Severity Suggested",
        "AI Severity Prediction Failed",
        "Comment Added",
        "Attachment Uploaded"
    },
    "Users": {
        "User Created",
        "User Updated",
        "User Status Changed",
        "Password Reset"
    },
    "Admin": {
        "Admin Action Authentication Failed",
        "Audit Logs Exported"
    }
}


AUDIT_ACTION_CATEGORY = {
    action: category
    for category, actions in AUDIT_CATEGORY_ACTIONS.items()
    for action in actions
}


def get_audit_category(action):
    return AUDIT_ACTION_CATEGORY.get(
        action,
        "Admin"
    )


def serialize_audit_log(log):
    return {
        "id": log.id,
        "username": (
            log.username_snapshot
            or (
                log.user.username
                if log.user
                else "Unknown"
            )
        ),
        "role": (
            log.role_snapshot
            or (
                log.user.role.name
                if log.user and log.user.role
                else "Unknown"
            )
        ),
        "action": log.action,
        "category": get_audit_category(
            log.action
        ),
        "details": log.details,
        "ipAddress": log.ip_address,
        "userAgent": log.user_agent,
        "createdAt": (
            (
                (
                    log.created_at.replace(tzinfo=timezone.utc)
                    if log.created_at.tzinfo is None
                    else log.created_at.astimezone(timezone.utc)
                )
                .isoformat()
                .replace("+00:00", "Z")
            )
            if log.created_at
            else None
        )
    }


def group_audit_logs(logs):
    groups = []

    for log in logs:

        serialized = serialize_audit_log(log)

        is_failure = (
            "failed"
            in str(log.action).lower()
        )

        if groups:

            current_group = groups[-1]

            if (
                is_failure
                and current_group["_isFailure"]
                and current_group["action"] == serialized["action"]
                and current_group["username"] == serialized["username"]
                and current_group["role"] == serialized["role"]
                and current_group["ipAddress"] == serialized["ipAddress"]
                and current_group["category"] == serialized["category"]
            ):

                current_group["entries"].append(
                    serialized
                )

                continue

        groups.append({
            **serialized,
            "_isFailure": is_failure,
            "entries": [
                serialized
            ]
        })

    for group in groups:

        entries = group.pop("entries")
        group.pop("_isFailure", None)

        group["count"] = len(entries)
        group["grouped"] = len(entries) > 1

        if group["grouped"]:

            group["groupKey"] = (
                str(entries[-1]["id"]) +
                "-" +
                str(entries[0]["id"])
            )

            group["details"] = (
                str(len(entries)) +
                " repeated failure events. Click to expand."
            )

            group["entries"] = entries

        else:

            group["groupKey"] = None

    return groups


# =========================================================
# AUDIT LOGS
# =========================================================


@admin_bp.route(
    "/audit-logs",
    methods=["GET"]
)
@limiter.limit("30 per minute", override_defaults=False)
def list_audit_logs():

    admin = get_sensitive_admin_user()

    if admin is None:

        return jsonify({
            "success": False,
            "message": "Administrator access required."
        }), 403

    try:
        page = int(
            request.args.get(
                "page",
                1
            )
        )
    except (TypeError, ValueError):
        page = 1

    try:
        per_page = int(
            request.args.get(
                "perPage",
                20
            )
        )
    except (TypeError, ValueError):
        per_page = 20

    page = max(page, 1)
    per_page = min(
        max(per_page, 1),
        50
    )

    search = request.args.get(
        "search",
        ""
    ).strip()

    category = request.args.get(
        "category",
        ""
    ).strip()

    archived_count = archive_old_audit_logs()

    if archived_count:
        db.session.commit()

    retention_cutoff = (
        datetime.now(timezone.utc) -
        timedelta(days=90)
    )

    query = (
        db.select(AuditLog)
        .outerjoin(
            User,
            AuditLog.user_id == User.id
        )
        .where(
            AuditLog.created_at >= retention_cutoff
        )
    )

    if search:

        search_pattern = f"%{search}%"

        query = query.where(
            or_(
                User.username.ilike(search_pattern),
                AuditLog.action.ilike(search_pattern),
                AuditLog.details.ilike(search_pattern),
                AuditLog.ip_address.ilike(search_pattern)
            )
        )

    if category:

        category_actions = AUDIT_CATEGORY_ACTIONS.get(
            category
        )

        if category_actions is None:

            return jsonify({
                "success": False,
                "message": "Invalid audit category."
            }), 400

        if category == "Admin":

            all_mapped_actions = set(
                AUDIT_ACTION_CATEGORY.keys()
            )

            query = query.where(
                ~AuditLog.action.in_(
                    all_mapped_actions
                )
            )

        else:

            query = query.where(
                AuditLog.action.in_(
                    category_actions
                )
            )

    raw_logs = db.session.scalars(
        query
        .order_by(
            AuditLog.created_at.desc(),
            AuditLog.id.desc()
        )
    ).all()

    grouped_logs = group_audit_logs(
        raw_logs
    )

    total = len(
        grouped_logs
    )

    start = (
        (page - 1) *
        per_page
    )

    page_logs = grouped_logs[
        start:start + per_page
    ]

    total_pages = max(
        1,
        (total + per_page - 1) //
        per_page
    )

    return jsonify({
        "success": True,
        "logs": page_logs,
        "pagination": {
            "page": page,
            "perPage": per_page,
            "total": total,
            "totalPages": total_pages,
            "hasPrevious": page > 1,
            "hasNext": page < total_pages
        },
        "retention": {
            "onlineDays": 90
        }
    }), 200


# =========================================================
# EXPORT AUDIT LOGS
# =========================================================

@admin_bp.route(
    "/audit-logs/export",
    methods=["POST"]
)
@limiter.limit("3 per minute; 30 per hour", override_defaults=False)
def export_audit_logs():

    admin = get_sensitive_admin_user()


    if admin is None:

        return jsonify({
            "success": False,
            "message": "Administrator access required."
        }), 403


    data, error = get_request_data()

    if error is not None:
        return error


    password_error, password_error_status = require_admin_action_password(
        admin,
        data
    )

    if password_error is not None:
        return password_error, password_error_status


    search = request.args.get(
        "search",
        ""
    ).strip()

    category = request.args.get(
        "category",
        ""
    ).strip()


    archived_count = archive_old_audit_logs()

    if archived_count:
        db.session.commit()

    retention_cutoff = (
        datetime.now(timezone.utc) -
        timedelta(days=90)
    )

    query = (
        db.select(AuditLog)
        .outerjoin(
            User,
            AuditLog.user_id == User.id
        )
        .where(
            AuditLog.created_at >= retention_cutoff
        )
    )


    if search:

        search_pattern = f"%{search}%"

        query = query.where(
            or_(
                User.username.ilike(search_pattern),
                AuditLog.action.ilike(search_pattern),
                AuditLog.details.ilike(search_pattern),
                AuditLog.ip_address.ilike(search_pattern)
            )
        )


    if category:

        category_actions = AUDIT_CATEGORY_ACTIONS.get(
            category
        )

        if category_actions is None:

            return jsonify({
                "success": False,
                "message": "Invalid audit category."
            }), 400

        if category == "Admin":

            all_mapped_actions = set(
                AUDIT_ACTION_CATEGORY.keys()
            )

            query = query.where(
                ~AuditLog.action.in_(
                    all_mapped_actions
                )
            )

        else:

            query = query.where(
                AuditLog.action.in_(
                    category_actions
                )
            )


    logs = db.session.scalars(
        query
        .order_by(
            AuditLog.created_at.desc(),
            AuditLog.id.desc()
        )
    ).all()


    generated_at = datetime.now(
        timezone.utc
    )


    def export_text(value):

        return (
            str(value if value is not None else "—")
            .replace("\r", " ")
            .replace("\n", " ")
            .strip()
        )


    lines = [

        "SECURE IT HELPDESK",
        "AUDIT LOG EXPORT",
        "",
        f"Generated (UTC): {generated_at.strftime('%Y-%m-%d %H:%M:%S')}",
        f"Generated By: {export_text(admin.username)}",
        f"Total Entries: {len(logs)}",
        "",
        "FILTERS",
        f"Search: {export_text(search) if search else 'All'}",
        f"Category: {export_text(category) if category else 'All categories'}",
        "",
        "=" * 80,
        ""
    ]


    for log in logs:

        username = (
            log.user.username
            if log.user
            else "Unknown"
        )

        role = (
            log.user.role.name
            if log.user and log.user.role
            else "Unknown"
        )

        created_at = (
            log.created_at.strftime(
                "%Y-%m-%d %H:%M:%S UTC"
            )
            if log.created_at
            else "—"
        )


        lines.extend([

            f"Audit ID: {log.id}",
            f"Date & Time: {created_at}",
            f"User: {export_text(username)}",
            f"Role: {export_text(role)}",
            f"Category: {export_text(get_audit_category(log.action))}",
            f"Action: {export_text(log.action)}",
            f"Details: {export_text(log.details)}",
            f"IP Address: {export_text(log.ip_address)}",
            "",
            "-" * 80,
            ""

        ])


    export_content = "\n".join(
        lines
    )


    create_audit_log(
        admin,
        "Audit Logs Exported",
        (
            f"Exported {len(logs)} audit log entries "
            f"to TXT. Search filter used: "
            f"{'Yes' if search else 'No'}; "
            f"Category filter: "
            f"'{export_text(category) if category else 'All categories'}'."
        )
    )

    db.session.commit()


    filename = (
        "audit-logs-"
        + generated_at.strftime(
            "%Y%m%d-%H%M%S"
        )
        + ".txt"
    )


    response = Response(
        export_content,
        mimetype="text/plain"
    )

    response.headers["Content-Disposition"] = (
        f'attachment; filename="{filename}"'
    )

    response.headers["Cache-Control"] = "no-store"


    return response, 200
