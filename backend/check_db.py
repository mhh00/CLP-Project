from app import app
from extensions import db
from models import (
    Role,
    Permission,
    User,
    Ticket,
    Comment,
    Attachment,
    TicketHistory,
    AuditLog,
    AIPrediction
)


EXPECTED_TABLES = {
    "roles",
    "permissions",
    "role_permissions",
    "users",
    "tickets",
    "comments",
    "attachments",
    "ticket_history",
    "audit_logs",
    "ai_predictions"
}


def count_records(model):
    return db.session.scalar(
        db.select(
            db.func.count()
        ).select_from(model)
    )


with app.app_context():

    print()
    print("========================================")
    print("SECURE IT HELPDESK DATABASE CHECK")
    print("========================================")
    print()


    # =====================================================
    # CHECK TABLES
    # =====================================================

    inspector = db.inspect(
        db.engine
    )

    actual_tables = set(
        inspector.get_table_names()
    )


    print("DATABASE TABLES:")
    print()


    for table in sorted(
        EXPECTED_TABLES
    ):

        if table in actual_tables:

            print(
                f"[OK]      {table}"
            )

        else:

            print(
                f"[MISSING] {table}"
            )


    missing_tables = (
        EXPECTED_TABLES -
        actual_tables
    )


    print()

    if missing_tables:

        print(
            "Database check FAILED."
        )

        print(
            "Missing:",
            ", ".join(
                sorted(missing_tables)
            )
        )

    else:

        print(
            "All expected tables exist."
        )


    # =====================================================
    # CHECK ROLES
    # =====================================================

    print()
    print("========================================")
    print("ROLES")
    print("========================================")
    print()


    roles = db.session.execute(
        db.select(Role)
        .order_by(Role.id)
    ).scalars().all()


    if not roles:

        print(
            "[WARNING] No roles found."
        )

    else:

        for role in roles:

            print(
                f"[OK] {role.name}"
            )

            print(
                f"     {role.description}"
            )


    # =====================================================
    # CHECK PERMISSIONS
    # =====================================================

    print()
    print("========================================")
    print("PERMISSIONS")
    print("========================================")
    print()


    permissions = db.session.execute(
        db.select(Permission)
        .order_by(Permission.id)
    ).scalars().all()


    if not permissions:

        print(
            "[WARNING] No permissions found."
        )

    else:

        for permission in permissions:

            print(
                f"[OK] {permission.name}"
            )


    # =====================================================
    # CHECK ROLE PERMISSIONS
    # =====================================================

    print()
    print("========================================")
    print("ROLE PERMISSIONS")
    print("========================================")
    print()


    for role in roles:

        print(
            f"{role.name}:"
        )


        permission_names = [
            permission.name
            for permission in role.permissions
        ]


        if not permission_names:

            print(
                "     [WARNING] No permissions assigned."
            )

        else:

            for permission_name in permission_names:

                print(
                    f"     [OK] {permission_name}"
                )


    # =====================================================
    # RECORD COUNTS
    # =====================================================

    print()
    print("========================================")
    print("USERS")
    print("========================================")
    print()


    users = db.session.execute(
        db.select(User)
        .order_by(User.id)
    ).scalars().all()


    for user in users:

        print(
            f"[OK] {user.username}"
        )

        print(
            f"     Email: {user.email}"
        )

        print(
            f"     Role:  {user.role.name}"
        )


    print()
    print("========================================")
    print("RECORD COUNTS")
    print("========================================")
    print()


    print(
        f"Users:           {count_records(User)}"
    )

    print(
        f"Tickets:         {count_records(Ticket)}"
    )

    print(
        f"Comments:        {count_records(Comment)}"
    )

    print(
        f"Attachments:     {count_records(Attachment)}"
    )

    print(
        f"Ticket History:  {count_records(TicketHistory)}"
    )

    print(
        f"Audit Logs:      {count_records(AuditLog)}"
    )

    print(
        f"AI Predictions:  {count_records(AIPrediction)}"
    )


    print()
    print("========================================")
    print("DATABASE CHECK COMPLETE")
    print("========================================")
    print()