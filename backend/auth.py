from flask import Blueprint, jsonify, request, session
from sqlalchemy import or_
from werkzeug.security import check_password_hash

from extensions import db
from models import User


auth_bp = Blueprint(
    "auth",
    __name__,
    url_prefix="/api/auth"
)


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

    session["session_version"] =
        user.session_version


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
# LOGOUT
# =========================================================

@auth_bp.route(
    "/logout",
    methods=["POST"]
)
def logout():

    session.clear()


    return jsonify({
        "success": True,
        "message": "Logout successful."
    }), 200