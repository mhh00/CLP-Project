import os

from datetime import timedelta
from pathlib import Path

from flask import (
    Flask,
    redirect,
    request,
    session,
    jsonify
)

from extensions import db

from werkzeug.exceptions import RequestEntityTooLarge


def create_app():

    app = Flask(
        __name__,
        instance_relative_config=True,
        static_folder="../frontend",
        static_url_path=""
    )


    # =====================================================
    # INSTANCE FOLDER
    # =====================================================

    Path(
        app.instance_path
    ).mkdir(
        parents=True,
        exist_ok=True
    )


    # =====================================================
    # DATABASE
    # =====================================================

    app.config["SQLALCHEMY_DATABASE_URI"] = (
        "sqlite:///helpdesk.db"
    )

    app.config[
        "SQLALCHEMY_TRACK_MODIFICATIONS"
    ] = False


    # =====================================================
    # SESSION SECURITY
    # =====================================================

    secret_key = os.environ.get(
        "SECRET_KEY"
    )


    if not secret_key:

        secret_key = (
            "development-only-change-this-secret-key"
        )

        print(
            "[WARNING] SECRET_KEY environment variable "
            "is not set. Using development key."
        )


    app.config[
        "SECRET_KEY"
    ] = secret_key


    app.config[
        "PERMANENT_SESSION_LIFETIME"
    ] = timedelta(
        hours=2
    )


    app.config[
        "SESSION_COOKIE_HTTPONLY"
    ] = True


    app.config[
        "SESSION_COOKIE_SAMESITE"
    ] = "Lax"


    app.config[
        "SESSION_COOKIE_SECURE"
    ] = False


    app.config[
        "SESSION_COOKIE_NAME"
    ] = "secure_helpdesk_session"


    # =====================================================
    # DATABASE INITIALIZATION
    # =====================================================

    db.init_app(
        app
    )

    # =====================================================
    # UPLOAD LIMIT
    # =====================================================

    app.config["MAX_CONTENT_LENGTH"] = (
        6 * 1024 * 1024
    )

    # =====================================================
    # PROTECTED FRONTEND PAGES
    # =====================================================

    protected_pages = {
        "/dashboard.html",
        "/my-tickets.html",
        "/index.html",
        "/ticket-details.html"
    }


    @app.before_request
    def protect_frontend_pages():

        path = request.path


        # Redirect unauthenticated users
        # away from protected pages.

        if path in protected_pages:

            user_id = session.get(
                "user_id"
            )


            if user_id is None:

                return redirect(
                    "/login.html"
                )


        # Prevent authenticated users from
        # going back to the login page.

        if path == "/login.html":

            user_id = session.get(
                "user_id"
            )


            if user_id is not None:

                return redirect(
                    "/dashboard.html"
                )


    # =====================================================
    # AUTHENTICATION
    # =====================================================

    from auth import auth_bp

    app.register_blueprint(
        auth_bp
    )

    # =====================================================
    # TICKET API
    # =====================================================

    from ticket_routes import tickets_bp

    app.register_blueprint(
        tickets_bp
    )

    # =====================================================
    # FRONTEND
    # =====================================================

    @app.route("/")
    def home():

        return app.send_static_file(
            "login.html"
        )


    # =====================================================
    # FILE UPLOAD ERROR HANDLER
    # =====================================================

    @app.errorhandler(
        RequestEntityTooLarge
    )
    def handle_file_too_large(error):

        return jsonify({
            "success": False,
            "message": "Upload is too large."
        }), 413


    return app


app = create_app()


if __name__ == "__main__":

    app.run(host="0.0.0.0", port=5000, debug=True)