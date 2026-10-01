from flask import Blueprint, jsonify

from sqlalchemy import func

from extensions import db
from models import User, Role, Ticket

from auth import get_user_from_session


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


    return user


# =========================================================
# ADMIN DASHBOARD STATISTICS
# =========================================================

@admin_bp.route(
    "/dashboard",
    methods=["GET"]
)
def dashboard_stats():

    user = get_admin_user()


    if user is None:

        return jsonify({
            "success": False,
            "message": "Administrator access required."
        }), 403


    # -----------------------------------------------------
    # FIND ROLE IDS
    # -----------------------------------------------------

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


    # -----------------------------------------------------
    # USER COUNTS
    # -----------------------------------------------------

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


    # -----------------------------------------------------
    # TICKET COUNTS
    # -----------------------------------------------------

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
            Ticket.status == "Resolved"
        )
    ) or 0


    # -----------------------------------------------------
    # RESPONSE
    # -----------------------------------------------------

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