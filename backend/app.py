import os
import hmac
import secrets

from datetime import timedelta
from pathlib import Path
import subprocess
import sys

from flask import (
    Flask,
    redirect,
    request,
    session,
    jsonify
)

from extensions import db, limiter

from flask_limiter.errors import RateLimitExceeded
from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.middleware.proxy_fix import ProxyFix


def ensure_ai_model():
    """
    Create the local severity model on a fresh checkout. Safe when several
    workers start at once (single-flight, see ai/severity_model.ensure_model).
    Docker already trains it during image build, so this is a no-op there.
    """
    try:
        from ai.severity_model import ensure_model

        print("[AI] Checking the severity model...")
        ensure_model()
        print("[AI] Severity model is ready.")
    except Exception as error:
        print(f"[WARNING] AI severity model could not be prepared: {error}")


def create_app():

    ensure_ai_model()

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

    # Shared rate-limit state is mandatory in multi-worker/production setups.
    # The in-memory backend is only a local-development fallback.
    app.config["RATELIMIT_STORAGE_URI"] = os.environ.get(
        "RATELIMIT_STORAGE_URI",
        "memory://"
    )
    app.config["RATELIMIT_HEADERS_ENABLED"] = True
    app.config["RATELIMIT_SWALLOW_ERRORS"] = False


    # =====================================================
    # SESSION SECURITY
    # =====================================================

    secret_key = os.environ.get(
        "SECRET_KEY"
    )


    if not secret_key:

        secret_file = (
            Path(app.instance_path) /
            "secret_key"
        )


        if secret_file.exists():

            secret_key = (
                secret_file
                .read_text(
                    encoding="utf-8"
                )
                .strip()
            )

        else:

            secret_key = (
                secrets.token_urlsafe(64)
            )


            secret_file.write_text(
                secret_key,
                encoding="utf-8"
            )


            print(
                "[INFO] Generated a new Flask secret key."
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


    secure_cookie_setting = os.environ.get(
        "SESSION_COOKIE_SECURE",
        "false"
    ).strip().lower()

    true_cookie_values = {"1", "true", "yes", "on"}
    false_cookie_values = {"0", "false", "no", "off"}

    if secure_cookie_setting not in (
        true_cookie_values | false_cookie_values
    ):
        raise RuntimeError(
            "SESSION_COOKIE_SECURE must be set to true or false."
        )

    # Keep localhost HTTP development usable, but explicitly enable Secure
    # cookies in compose.production.yaml, where Nginx terminates HTTPS.
    app.config["SESSION_COOKIE_SECURE"] = (
        secure_cookie_setting in true_cookie_values
    )


    app.config[
        "SESSION_COOKIE_NAME"
    ] = "secure_helpdesk_session"


    # =====================================================
    # DATABASE INITIALIZATION
    # =====================================================

    db.init_app(
        app
    )

    limiter.init_app(app)

    if app.config["RATELIMIT_STORAGE_URI"].startswith("memory://"):
        app.logger.warning(
            "Rate limiting is using in-memory storage. This is only suitable "
            "for local, single-process development; use Redis for deployment."
        )

    # Trust forwarded client information only when an explicitly configured,
    # trusted reverse proxy sits in front of this application. The proxy must
    # overwrite forwarded headers and direct access to the app must be blocked.
    try:
        trusted_proxy_count = int(
            os.environ.get("TRUSTED_PROXY_COUNT", "0")
        )
    except ValueError as error:
        raise RuntimeError(
            "TRUSTED_PROXY_COUNT must be a non-negative integer."
        ) from error

    if trusted_proxy_count < 0:
        raise RuntimeError(
            "TRUSTED_PROXY_COUNT must be a non-negative integer."
        )

    if trusted_proxy_count:
        app.wsgi_app = ProxyFix(
            app.wsgi_app,
            x_for=trusted_proxy_count,
            x_proto=trusted_proxy_count
        )

    with app.app_context():

        from init_db import initialize_database

        initialize_database()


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
        "/ticket-details.html",
        "/support-dashboard.html",
        "/admin-dashboard.html",
        "/user-management.html",
        "/audit-logs.html",
        "/admin-reauth.html"
    }


    # =====================================================
    # PAGE ACCESS CONTROL
    # =====================================================

    @app.before_request
    def protect_pages():

        # -------------------------------------------------
        # REQUIRE LOGIN FOR PROTECTED PAGES
        # -------------------------------------------------

        if request.path in protected_pages:

            if "user_id" not in session:

                return redirect(
                    "/login.html"
                )


            # ---------------------------------------------
            # IT SUPPORT DASHBOARD ACCESS
            # ---------------------------------------------

            if request.path == "/support-dashboard.html":

                from auth import get_user_from_session

                user = get_user_from_session()


                if user is None:

                    return redirect(
                        "/login.html"
                    )


                if (
                    user.role is None
                    or user.role.name not in {
                        "IT Support",
                        "Administrator"
                    }
                ):

                    return redirect(
                        "/dashboard.html"
                    )

            # ---------------------------------------------
            # ADMINISTRATOR DASHBOARD ACCESS
            # ---------------------------------------------

            if request.path == "/admin-reauth.html":

                from auth import get_user_from_session

                user = get_user_from_session()


                if user is None:

                    return redirect(
                        "/login.html"
                    )


                if (
                    user.role is None
                    or user.role.name != "Administrator"
                ):

                    return redirect(
                        "/dashboard.html"
                    )


            if request.path in {
                "/user-management.html",
                "/audit-logs.html"
            }:

                from auth import (
                    get_user_from_session,
                    is_admin_reauthenticated
                )

                user = get_user_from_session()


                if user is None:

                    return redirect(
                        "/login.html"
                    )


                if (
                    user.role is None
                    or user.role.name != "Administrator"
                ):

                    if user.role is not None and user.role.name == "IT Support":

                        return redirect(
                            "/support-dashboard.html"
                        )

                    return redirect(
                        "/dashboard.html"
                    )


                if not is_admin_reauthenticated(user):

                    return redirect(
                        "/admin-reauth.html?next=" +
                        request.path
                    )


        # -------------------------------------------------
        # PREVENT LOGGED-IN USERS FROM RETURNING TO LOGIN
        # -------------------------------------------------

        if (
            request.path == "/login.html"
            and "user_id" in session
        ):

            from auth import get_user_from_session

            user = get_user_from_session()


            if (
                user is not None
                and user.role is not None
            ):

                if user.role.name == "Administrator":

                    return redirect(
                        "/admin-dashboard.html"
                    )


                if user.role.name == "IT Support":

                    return redirect(
                        "/support-dashboard.html"
                    )


            return redirect(
                "/dashboard.html"
            )


    # =====================================================
    # CSRF PROTECTION FOR STATE-CHANGING API REQUESTS
    # =====================================================

    @app.before_request
    def enforce_api_csrf():
        safe_methods = {"GET", "HEAD", "OPTIONS", "TRACE"}

        if (
            not request.path.startswith("/api/")
            or request.method in safe_methods
        ):
            return None

        expected_token = session.get("_csrf_token")
        supplied_token = request.headers.get("X-CSRF-Token", "")

        if (
            not expected_token
            or not supplied_token
            or not hmac.compare_digest(str(expected_token), supplied_token)
        ):
            response = jsonify({
                "success": False,
                "code": "CSRF_TOKEN_INVALID",
                "message": (
                    "The request security token is missing or expired. "
                    "Please retry the action; refresh the page if the problem continues."
                )
            })
            response.status_code = 400
            response.headers["Cache-Control"] = "no-store"
            return response


    @app.route("/api/csrf-token", methods=["GET"])
    def issue_csrf_token():
        token = session.get("_csrf_token")

        if not token:
            token = secrets.token_urlsafe(32)
            session["_csrf_token"] = token

        response = jsonify({"csrfToken": token})
        response.headers["Cache-Control"] = "no-store"
        response.headers["Pragma"] = "no-cache"
        return response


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
    # ADMINISTRATOR API
    # =====================================================

    from admin_routes import admin_bp

    app.register_blueprint(
        admin_bp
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
    # RATE LIMIT RESPONSE
    # =====================================================

    @app.errorhandler(RateLimitExceeded)
    def handle_rate_limit_exceeded(error):
        # Do not write an audit/database row per rejected request: under a flood,
        # that would turn the protection mechanism into another resource sink.
        response = jsonify({
            "success": False,
            "code": "RATE_LIMITED",
            "message": "Too many requests. Please slow down and try again shortly."
        })
        response.status_code = 429
        # Endpoint limits have different windows; one minute is a conservative
        # retry hint for this generic application-level limiter response.
        response.headers["Retry-After"] = "60"
        response.headers["Cache-Control"] = "no-store"
        return response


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

    debug_mode = (
        os.environ.get(
            "FLASK_DEBUG",
            "0"
        ).lower()
        in {
            "1",
            "true",
            "yes"
        }
    )


    app.run(
        host=os.environ.get("FLASK_HOST", "127.0.0.1"),
        port=5000,
        debug=debug_mode
    )