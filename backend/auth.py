import hashlib
import hmac
import time

from flask import Blueprint, current_app, jsonify, request, session
from sqlalchemy import delete, or_
from werkzeug.security import (
    check_password_hash,
    generate_password_hash
)

from extensions import db, limiter
from models import AuditLog, LoginAttempt, User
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
# - account lockouts escalate: 15 minutes, 1 hour, then up to 24 hours
# - IP lockouts escalate more gently: 5 minutes, 15 minutes, then up to 1 hour
# - indefinite locks from the previous policy remain admin-cleared for compatibility
LOGIN_FAILURE_WINDOW_SECONDS = 15 * 60
ACCOUNT_FAILURE_LIMIT = 10
IP_FAILURE_LIMIT = 20
ACCOUNT_LOCKOUT_DURATIONS_SECONDS = (15 * 60, 60 * 60, 24 * 60 * 60)
IP_LOCKOUT_DURATIONS_SECONDS = (5 * 60, 15 * 60, 60 * 60)
LOGIN_ATTEMPT_RETENTION_SECONDS = 30 * 24 * 60 * 60
BLOCKED_LOGIN_AUDIT_INTERVAL_SECONDS = 30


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
    Return -1 for a legacy indefinite lock, positive seconds for an active
    timed lock, or 0 when no active lock remains.
    """
    if bucket is None:
        return 0

    if bucket.locked_until is not None:
        # Older versions represented indefinite locks with a zero timestamp.
        if bucket.locked_until <= 0:
            return -1

        if bucket.locked_until > now:
            return bucket.locked_until - now

        # The lock expired. Reset this attempt window, but retain lockout_level
        # so repeated lockouts progressively become longer.
        bucket.locked_until = None
        bucket.failure_count = 0
        bucket.window_started_at = now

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
        bucket.lockout_level += 1
        durations = (
            ACCOUNT_LOCKOUT_DURATIONS_SECONDS
            if scope == "account"
            else IP_LOCKOUT_DURATIONS_SECONDS
        )
        duration_index = min(
            bucket.lockout_level - 1,
            len(durations) - 1
        )
        bucket.locked_until = now + durations[duration_index]

    return _remaining_lock_seconds(bucket, now)


def _login_lockout_message(remaining_seconds, source_ip=False):
    if remaining_seconds < 0:
        if source_ip:
            return (
                "Too many failed login attempts from this network. "
                "Access is blocked until an administrator resets the legacy lockout."
            )

        return (
            "Too many failed login attempts. "
            "This identifier is locked until an administrator resets the legacy lockout."
        )

    remaining_seconds = max(1, int(remaining_seconds))
    if remaining_seconds >= 60 * 60:
        hours = max(1, (remaining_seconds + 3600 - 1) // 3600)
        duration_text = f"{hours} hour" + ("s" if hours != 1 else "")
    else:
        minutes = max(1, (remaining_seconds + 59) // 60)
        duration_text = f"{minutes} minute" + ("s" if minutes != 1 else "")

    if source_ip:
        return (
            "Too many failed login attempts from this network. "
            f"Please try again in about {duration_text}."
        )
    return (
        "Too many failed login attempts. "
        f"Please try again in about {duration_text}."
    )


def _login_lockout_response(remaining_seconds, source_ip=False):
    """Build a 429 response and include a retry hint for timed lockouts."""
    response = jsonify({
        "success": False,
        "message": _login_lockout_message(
            remaining_seconds,
            source_ip=source_ip
        )
    })
    response.status_code = 429
    response.headers["Cache-Control"] = "no-store"

    # Legacy indefinite locks have no reliable retry time.
    if remaining_seconds > 0:
        response.headers["Retry-After"] = str(max(1, int(remaining_seconds)))

    return response


def _record_blocked_login_attempt(bucket, now):
    """
    Count rejected requests and keep a live, aggregated audit entry.

    The audit row is created on the first blocked request, then its details are
    updated as more requests arrive. A new row is created at most once every
    30 seconds per lockout bucket. This keeps short scripted bursts visible
    without inserting one audit row for every rejected request.
    """
    bucket.blocked_request_count = int(
        bucket.blocked_request_count or 0
    ) + 1
    bucket.last_blocked_at = now

    previous_audit_at = bucket.last_block_audit_at
    should_start_summary = (
        previous_audit_at is None
        or now - previous_audit_at >= BLOCKED_LOGIN_AUDIT_INTERVAL_SECONDS
        or bucket.blocked_audit_log_id is None
    )

    if should_start_summary:
        details = (
            f"1 login request was rejected while an active {bucket.scope} "
            f"lockout (record ID {bucket.id}) was in effect. "
            f"Cumulative rejected requests for this lockout: "
            f"{bucket.blocked_request_count}."
        )
        audit_log = create_audit_log(
            None,
            "Login Attempts Blocked",
            details
        )
        db.session.flush()

        bucket.blocked_audit_log_id = audit_log.id
        bucket.blocked_audit_start_count = bucket.blocked_request_count
        bucket.last_block_audit_at = now

    else:
        requests_in_summary = (
            bucket.blocked_request_count
            - int(bucket.blocked_audit_start_count or 0)
            + 1
        )
        audit_log = db.session.get(
            AuditLog,
            bucket.blocked_audit_log_id
        )

        if audit_log is not None:
            audit_log.details = (
                f"{requests_in_summary} login requests were rejected during "
                f"this summary interval for the active {bucket.scope} lockout "
                f"(record ID {bucket.id}). Cumulative rejected requests for "
                f"this lockout: {bucket.blocked_request_count}."
            )
        else:
            # If the referenced event was archived or removed, begin a new
            # summary row instead of losing visibility of new blocked traffic.
            audit_log = create_audit_log(
                None,
                "Login Attempts Blocked",
                (
                    f"1 login request was rejected while an active "
                    f"{bucket.scope} lockout (record ID {bucket.id}) was in "
                    f"effect. Cumulative rejected requests for this lockout: "
                    f"{bucket.blocked_request_count}."
                )
            )
            db.session.flush()
            bucket.blocked_audit_log_id = audit_log.id
            bucket.blocked_audit_start_count = bucket.blocked_request_count
            bucket.last_block_audit_at = now

    # Update the aggregate counter on every rejection, but limit the number
    # of audit rows to one per summary interval for each lockout bucket.
    db.session.commit()


def _prune_login_attempts(now):
    """
    Remove stale unlocked/expired records after 30 days.

    Legacy indefinite locks (locked_until <= 0) and active timed locks must
    never be pruned. Retaining the row preserves the escalation level.
    """
    stale_record = (
        LoginAttempt.last_attempt_at
        < now - LOGIN_ATTEMPT_RETENTION_SECONDS
    )
    no_active_lock = or_(
        LoginAttempt.locked_until.is_(None),
        (
            (LoginAttempt.locked_until > 0)
            & (LoginAttempt.locked_until <= now)
        )
    )
    db.session.execute(
        delete(LoginAttempt).where(
            stale_record,
            no_active_lock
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
@limiter.limit("20 per minute; 300 per hour", override_defaults=False)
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
        _record_blocked_login_attempt(
            ip_bucket,
            now
        )
        return _login_lockout_response(
            ip_remaining,
            source_ip=True
        )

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
        _record_blocked_login_attempt(
            account_bucket,
            now
        )
        return _login_lockout_response(account_remaining)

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

        lockout_details = []

        if account_remaining:
            account_lockout = _get_login_attempt_bucket(
                "account",
                account_key
            )
            account_lockout_duration = (
                max(0, account_lockout.locked_until - now)
                if account_lockout is not None
                and account_lockout.locked_until is not None
                and account_lockout.locked_until > 0
                else None
            )
            lockout_details.append(
                "Account/identifier lockout triggered "
                f"(lockout level {account_lockout.lockout_level}, "
                f"duration {account_lockout_duration} seconds)."
            )

        if ip_remaining:
            ip_lockout = _get_login_attempt_bucket(
                "ip",
                source_ip
            )
            ip_lockout_duration = (
                max(0, ip_lockout.locked_until - now)
                if ip_lockout is not None
                and ip_lockout.locked_until is not None
                and ip_lockout.locked_until > 0
                else None
            )
            lockout_details.append(
                "Source IP lockout triggered "
                f"(lockout level {ip_lockout.lockout_level}, "
                f"duration {ip_lockout_duration} seconds)."
            )

        if lockout_details:
            create_audit_log(
                None,
                "Login Lockout Triggered",
                " ".join(lockout_details)
            )

        _prune_login_attempts(now)
        db.session.commit()

        if account_remaining:
            return _login_lockout_response(account_remaining)

        if ip_remaining:
            return _login_lockout_response(
                ip_remaining,
                source_ip=True
            )

        return jsonify({
            "success": False,
            "message": "Invalid username or password."
        }), 401


    # A successful login clears recent failures but preserves the lockout
    # escalation level so repeated lockouts gradually become longer.
    if account_bucket is not None:
        account_bucket.failure_count = 0
        account_bucket.window_started_at = now
        account_bucket.locked_until = None

    # Keep last_attempt_at tied to the last failed attempt. That lets the
    # normal 30-day pruning remove old escalation history after a quiet period.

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
@limiter.limit("6 per minute; 30 per hour", override_defaults=False)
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
@limiter.limit("5 per hour; 20 per day", override_defaults=False)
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