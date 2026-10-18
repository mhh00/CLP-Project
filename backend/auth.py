import hashlib
import hmac
import time

from flask import Blueprint, current_app, jsonify, request, session
from sqlalchemy import delete, or_
from werkzeug.security import (
    check_password_hash,
    generate_password_hash
)

from extensions import db
from models import LoginAttempt, User
from audit_utils import create_audit_log


auth_bp = Blueprint(
    "auth",
    __name__,
    url_prefix="/api/auth"
)


# Administrator password re-verification remains valid for a short period.
ADMIN_REAUTH_TIMEOUT_SECONDS = 5 * 60

# Login security policy:
# - 10 failed attempts for one account/identifier within 15 minutes
# - 20 failed attempts from one IP within 15 minutes
# - account and IP lockouts remain active until an administrator clears them
LOGIN_FAILURE_WINDOW_SECONDS = 15 * 60
ACCOUNT_FAILURE_LIMIT = 10
IP_FAILURE_LIMIT = 20
LOGIN_ATTEMPT_RETENTION_SECONDS = 24 * 60 * 60


def _login_attempt_key(scope, value):
    """Return a keyed hash so submitted identifiers/IPs aren't stored in this table."""
    secret = current_app.config["SECRET_KEY"].encode("utf-8")
    message = f"{scope}:{value}".encode("utf-8")
    return hmac.new(secret, message, hashlib.sha256).hexdigest()


def _get_login_attempt_bucket(scope, value):
    key_hash = _login_attempt_key(scope, value)
    return db.session.scalar(
        db.select(LoginAttempt).where(
            LoginAttempt.scope == scope,
            LoginAttempt.key_hash == key_hash
        )
    )


def _remaining_lock_seconds(bucket, now):
    """
    Return -1 for an indefinite lock, or 0 when no active lock exists.

    Any non-NULL locked_until value means the row is locked. A value of zero
    represents a new indefinite lock. Existing timed-lock rows also become
    indefinite under this policy and require an administrator to clear them.
    """
    if bucket is None:
        return 0

    if bucket.locked_until is not None:
        return -1

    if now - bucket.window_started_at >= LOGIN_FAILURE_WINDOW_SECONDS:
        bucket.failure_count = 0
        bucket.window_started_at = now

    return 0


def _record_login_failure(scope, value, limit, now):
    """Persist one failure and return remaining lockout seconds, if triggered."""
    bucket = _get_login_attempt_bucket(scope, value)

    if bucket is None:
        bucket = LoginAttempt(
            scope=scope,
            key_hash=_login_attempt_key(scope, value),
            failure_count=0,
            window_started_at=now,
            last_attempt_at=now
        )
        db.session.add(bucket)
    else:
        remaining = _remaining_lock_seconds(bucket, now)
        if remaining:
            return remaining

    if now - bucket.window_started_at >= LOGIN_FAILURE_WINDOW_SECONDS:
        bucket.failure_count = 0
        bucket.window_started_at = now

    bucket.failure_count += 1
    bucket.last_attempt_at = now

    if bucket.failure_count >= limit:
        # Zero marks a permanent lock; any non-NULL value means locked.
        bucket.locked_until = 0

    return _remaining_lock_seconds(bucket, now)


def _login_lockout_message(remaining_seconds, source_ip=False):
    if remaining_seconds < 0:
        if source_ip:
            return (
                "Too many failed login attempts from this network. "
                "Access is blocked until an administrator resets the lockout."
            )

        return (
            "Too many failed login attempts. "
            "This identifier is locked until an administrator resets the lockout."
        )

    minutes = max(1, (int(remaining_seconds) + 59) // 60)
    unit = "minute" if minutes == 1 else "minutes"
    if source_ip:
        return (
            "Too many failed login attempts from this network. "
            f"Please try again in about {minutes} {unit}."
        )
    return (
        "Too many failed login attempts. "
        f"Please try again in about {minutes} {unit}."
    )


def _prune_login_attempts(now):
    """
    Remove old, unlocked records while retaining indefinite lockouts.

    Locked records must never be pruned automatically; doing so would silently
    release a lock after the retention period.
    """
    db.session.execute(
        delete(LoginAttempt).where(
            LoginAttempt.last_attempt_at
            < now - LOGIN_ATTEMPT_RETENTION_SECONDS,
            LoginAttempt.locked_until.is_(None)
        )
    )



def is_admin_reauthenticated(user):
    """Return True when an Administrator recently re-entered their password."""

    if (
        user is None
        or user.role is None
        or user.role.name != "Administrator"
    ):
        return False

    try:
        expires_at = float(
            session.get(
                "admin_reauth_until",
                0
            )
        )
    except (TypeError, ValueError):
        return False

    return expires_at > time.time()



def get_user_from_session():
    """
    Get the currently authenticated user from the Flask session.
    """

    user_id = session.get("user_id")

    if user_id is None:
        return None

    user = db.session.get(
        User,
        user_id
    )

    if user is None:

        session.clear()

        return None


    if (
        session.get("session_version")
        != user.session_version
    ):

        session.clear()

        return None


    if not user.is_active:

        session.clear()

        return None


    return user


# =========================================================
# LOGIN
# =========================================================

@auth_bp.route(
    "/login",
    methods=["POST"]
)
def login():

    data = request.get_json(
        silent=True
    )


    if not isinstance(data, dict):

        return jsonify({
            "success": False,
            "message": "Invalid request."
        }), 400


    identifier = str(
        data.get("username", "")
    ).strip()


    password = str(
        data.get("password", "")
    )


    if not identifier or not password:

        return jsonify({
            "success": False,
            "message": "Username and password are required."
        }), 400


    now = int(time.time())
    source_ip = request.remote_addr or "unknown"

    # Check source-IP lockout before performing password-hash verification.
    ip_bucket = _get_login_attempt_bucket("ip", source_ip)
    ip_remaining = _remaining_lock_seconds(ip_bucket, now)
    if ip_remaining:
        return jsonify({
            "success": False,
            "message": _login_lockout_message(
                ip_remaining,
                source_ip=True
            )
        }), 429

    # -----------------------------------------------------
    # FIND USER BY USERNAME OR EMAIL
    # -----------------------------------------------------

    user = db.session.scalar(
        db.select(User).where(
            or_(
                User.username == identifier,
                User.email == identifier
            )
        )
    )


    # Use a canonical account key when the user exists, so entering the
    # same account by username or email shares one lockout. Unknown identifiers
    # are tracked too, keeping the lockout response from revealing account existence.
    account_key = (
        f"user:{user.id}"
        if user is not None
        else f"identifier:{identifier.casefold()}"
    )
    account_bucket = _get_login_attempt_bucket("account", account_key)
    account_remaining = _remaining_lock_seconds(account_bucket, now)

    if account_remaining:
        return jsonify({
            "success": False,
            "message": _login_lockout_message(account_remaining)
        }), 429

    # -----------------------------------------------------
    # VERIFY PASSWORD
    # -----------------------------------------------------

    if (
        user is None
        or not user.is_active
        or not check_password_hash(
            user.password_hash,
            password
        )
    ):

        account_remaining = _record_login_failure(
            "account",
            account_key,
            ACCOUNT_FAILURE_LIMIT,
            now
        )
        ip_remaining = _record_login_failure(
            "ip",
            source_ip,
            IP_FAILURE_LIMIT,
            now
        )

        details = "Failed authentication attempt."
        if account_remaining:
            details += " Identifier lockout started."
        if ip_remaining:
            details += " Source IP lockout started."

        create_audit_log(
            None,
            "Login Failed",
            details
        )

        _prune_login_attempts(now)
        db.session.commit()

        if account_remaining:
            return jsonify({
                "success": False,
                "message": _login_lockout_message(account_remaining)
            }), 429

        if ip_remaining:
            return jsonify({
                "success": False,
                "message": _login_lockout_message(
                    ip_remaining,
                    source_ip=True
                )
            }), 429

        return jsonify({
            "success": False,
            "message": "Invalid username or password."
        }), 401


    # A successful login clears that account's failed-attempt history.
    if account_bucket is not None:
        db.session.delete(account_bucket)

    _prune_login_attempts(now)

    # -----------------------------------------------------
    # CREATE SESSION
    # -----------------------------------------------------

    session.clear()

    session.permanent = True

    session["user_id"] = user.id

    session["session_version"] = user.session_version


    create_audit_log(
        user,
        "Login Successful",
        "User logged in successfully."
    )

    db.session.commit()


    # -----------------------------------------------------
    # RETURN USER INFORMATION
    # -----------------------------------------------------

    permissions = [
        permission.name
        for permission in user.role.permissions
    ]


    return jsonify({
        "success": True,
        "message": "Login successful.",
        "user": {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "role": user.role.name,
            "isActive": user.is_active,
            "office": user.office_name,
            "officeLocation": user.office_location,
            "phoneNumber": user.phone_number,
            "permissions": permissions
        }
    }), 200


# =========================================================
# ADMINISTRATOR PASSWORD RE-VERIFICATION
# =========================================================

@auth_bp.route(
    "/admin-reauth",
    methods=["POST"]
)
def admin_reauth():

    user = get_user_from_session()


    if user is None:

        return jsonify({
            "success": False,
            "message": "Authentication required."
        }), 401


    if (
        user.role is None
        or user.role.name != "Administrator"
    ):

        return jsonify({
            "success": False,
            "message": "Administrator access required."
        }), 403


    data = request.get_json(
        silent=True
    )


    if not isinstance(data, dict):

        return jsonify({
            "success": False,
            "message": "Invalid request."
        }), 400


    password = str(
        data.get(
            "password",
            ""
        )
    )


    if not password:

        return jsonify({
            "success": False,
            "message": "Password is required."
        }), 400


    if not check_password_hash(
        user.password_hash,
        password
    ):

        create_audit_log(
            user,
            "Admin Reauthentication Failed",
            "Administrator password re-verification failed."
        )

        db.session.commit()

        return jsonify({
            "success": False,
            "message": "Incorrect password."
        }), 401


    session["admin_reauth_until"] = (
        int(time.time()) +
        ADMIN_REAUTH_TIMEOUT_SECONDS
    )


    create_audit_log(
        user,
        "Admin Reauthentication Successful",
        "Administrator password re-verification succeeded."
    )

    db.session.commit()


    return jsonify({
        "success": True,
        "message": "Administrator verification successful.",
        "expiresIn": ADMIN_REAUTH_TIMEOUT_SECONDS
    }), 200


# =========================================================
# CURRENT USER
# =========================================================

@auth_bp.route(
    "/me",
    methods=["GET"]
)
def current_user():

    user = get_user_from_session()


    if user is None:

        return jsonify({
            "authenticated": False,
            "message": "Not authenticated."
        }), 401


    permissions = [
        permission.name
        for permission in user.role.permissions
    ]


    return jsonify({
        "authenticated": True,
        "user": {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "role": user.role.name,
            "isActive": user.is_active,
            "office": user.office_name,
            "officeLocation": user.office_location,
            "phoneNumber": user.phone_number,
            "permissions": permissions
        }
    }), 200


# =========================================================
# CHANGE PASSWORD
# =========================================================

@auth_bp.route(
    "/change-password",
    methods=["POST"]
)
def change_password():

    user = get_user_from_session()


    if user is None:

        return jsonify({
            "success": False,
            "message": "Authentication required."
        }), 401


    data = request.get_json(
        silent=True
    )


    if not isinstance(data, dict):

        return jsonify({
            "success": False,
            "message": "Invalid request."
        }), 400


    current_password = str(
        data.get("currentPassword", "")
    )


    new_password = str(
        data.get("newPassword", "")
    )


    if not current_password or not new_password:

        return jsonify({
            "success": False,
            "message": "Current and new passwords are required."
        }), 400


    if not check_password_hash(
        user.password_hash,
        current_password
    ):

        return jsonify({
            "success": False,
            "message": "Current password is incorrect."
        }), 401


    if len(new_password) < 8:

        return jsonify({
            "success": False,
            "message": "New password must contain at least 8 characters."
        }), 400


    if new_password == current_password:

        return jsonify({
            "success": False,
            "message": "New password must be different from the current password."
        }), 400


    user.password_hash = generate_password_hash(
        new_password
    )

    # Invalidate other active sessions while keeping
    # the current authenticated session active.
    user.session_version += 1

    # Changing the password invalidates the current administrator
    # re-authentication window, requiring the new password again.
    session.pop(
        "admin_reauth_until",
        None
    )


    create_audit_log(
        user,
        "Password Changed",
        "User changed their password."
    )

    db.session.commit()


    session["session_version"] = user.session_version


    return jsonify({
        "success": True,
        "message": "Password changed successfully."
    }), 200


# =========================================================
# LOGOUT
# =========================================================

@auth_bp.route(
    "/logout",
    methods=["POST"]
)
def logout():

    user = get_user_from_session()

    if user is not None:
        create_audit_log(
            user,
            "Logout",
            "User logged out."
        )
        db.session.commit()

    session.clear()


    return jsonify({
        "success": True,
        "message": "Logout successful."
    }), 200