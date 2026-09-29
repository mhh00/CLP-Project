from datetime import datetime, timezone

from app import app
from extensions import db

from models import (
    User,
    Ticket,
    Comment,
    TicketHistory
)


DEMO_TICKETS = [

    {
        "ticket_number": "TKT-1024",
        "title": "VPN Connection Problem",
        "category": "Network",
        "priority": "High",
        "status": "Open",
        "description":
            "I am unable to connect to the company VPN. "
            "The connection worked normally yesterday, "
            "but today the VPN client fails when I try "
            "to connect to the company network.",
        "assigned_username": None
    },

    {
        "ticket_number": "TKT-1023",
        "title": "Company Email Not Working",
        "category": "Software",
        "priority": "Medium",
        "status": "In Progress",
        "description":
            "I am unable to send emails from my company "
            "account. Incoming emails are working normally.",
        "assigned_username": "it_support"
    },

    {
        "ticket_number": "TKT-1022",
        "title": "Software Installation",
        "category": "Software",
        "priority": "Low",
        "status": "Resolved",
        "description":
            "I requested the installation of the required "
            "software on my workstation.",
        "assigned_username": "it_support"
    },

    {
        "ticket_number": "TKT-1021",
        "title": "Password Reset Request",
        "category": "Account & Access",
        "priority": "Medium",
        "status": "Resolved",
        "description":
            "I was unable to access my account and required "
            "a password reset.",
        "assigned_username": "it_support"
    },

    {
        "ticket_number": "TKT-1020",
        "title": "Suspicious Email Received",
        "category": "Security",
        "priority": "High",
        "status": "In Progress",
        "description":
            "I received a suspicious email that may be "
            "a phishing attempt.",
        "assigned_username": "it_support"
    },

    {
        "ticket_number": "TKT-1019",
        "title": "Account Locked",
        "category": "Account & Access",
        "priority": "Critical",
        "status": "Open",
        "description":
            "I am unable to access my company account "
            "because it has been locked.",
        "assigned_username": None
    }

]


with app.app_context():

    employee = db.session.scalar(
        db.select(User).where(
            User.username == "employee"
        )
    )


    if employee is None:

        print(
            "[ERROR] Employee user does not exist."
        )

        print(
            "Run: python seed_users.py"
        )

        raise SystemExit(1)


    existing_count = db.session.scalar(
        db.select(
            db.func.count()
        ).select_from(Ticket)
    )


    if existing_count > 0:

        print(
            "[SKIP] Tickets already exist."
        )

        raise SystemExit(0)


    now = datetime.now(
        timezone.utc
    )


    for data in DEMO_TICKETS:

        assigned_agent = None


        if data["assigned_username"]:

            assigned_agent = db.session.scalar(
                db.select(User).where(
                    User.username ==
                    data["assigned_username"]
                )
            )


        ticket = Ticket(

            ticket_number=
                data["ticket_number"],

            title=
                data["title"],

            description=
                data["description"],

            category=
                data["category"],

            priority=
                data["priority"],

            status=
                data["status"],

            user_id=
                employee.id,

            assigned_agent_id=
                (
                    assigned_agent.id
                    if assigned_agent
                    else None
                ),

            created_at=
                now,

            updated_at=
                now

        )


        db.session.add(
            ticket
        )


        db.session.flush()


        history = TicketHistory(

            ticket_id=
                ticket.id,

            user_id=
                employee.id,

            action=
                "Ticket Created",

            new_value=
                data["status"],

            created_at=
                now

        )


        db.session.add(
            history
        )


    # Add the original VPN demo comment

    vpn_ticket = db.session.scalar(
        db.select(Ticket).where(
            Ticket.ticket_number ==
            "TKT-1024"
        )
    )


    if vpn_ticket:

        comment = Comment(

            ticket_id=
                vpn_ticket.id,

            user_id=
                employee.id,

            message=
                "I am unable to connect to the VPN "
                "from my office computer.",

            created_at=
                now

        )


        db.session.add(
            comment
        )


    db.session.commit()


    print(
        "[OK] Demo tickets added to database."
    )