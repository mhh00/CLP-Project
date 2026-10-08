from flask import Blueprint, jsonify, request, session

import time
from sqlalchemy import or_
from werkzeug.security import (
    check_password_hash,
    generate_password_hash
)

from extensions import db
from models import User
from audit_utils import create_audit_log


auth_bp = Blueprint(
    "auth",
    __name__,
    url_prefix="/api/auth"
)


# Administrator password re-verification remains valid for a short period.
ADMIN_REAUTH_TIMEOUT_SECONDS = 5 * 60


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

        create_audit_log(
            None,
            "Login Failed",
            "Failed authentication attempt."
        )

        db.session.commit()

        return jsonify({
            "success": False,
            "message": "Invalid username or password."
        }), 401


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
            "officeNumber": user.office_number,
            "officeName": user.office_name,
            "officeLocation": user.office_location,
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
            "officeNumber": user.office_number,
            "officeName": user.office_name,
            "officeLocation": user.office_location,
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