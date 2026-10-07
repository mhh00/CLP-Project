from app import app
from extensions import db
from models import Ticket


TARGET_TICKET_NUMBER = "TKT-QN5QM1"


with app.app_context():

    target_ticket = db.session.execute(
        db.select(Ticket).where(
            Ticket.ticket_number == TARGET_TICKET_NUMBER
        )
    ).scalar_one_or_none()


    if target_ticket is None:

        print(
            f"Ticket {TARGET_TICKET_NUMBER} was not found."
        )

        raise SystemExit(1)


    old_tickets = db.session.scalars(
        db.select(Ticket)
        .where(
            Ticket.created_at < target_ticket.created_at
        )
        .order_by(
            Ticket.created_at.asc()
        )
    ).all()


    print(
        f"Target ticket: {TARGET_TICKET_NUMBER}"
    )

    print(
        f"Target submitted at: {target_ticket.created_at}"
    )

    print(
        f"Tickets to delete: {len(old_tickets)}"
    )


    if not old_tickets:

        print(
            "No tickets were submitted before the target ticket."
        )

        raise SystemExit(0)


    for ticket in old_tickets:

        print(
            f"Deleting {ticket.ticket_number} "
            f"({ticket.created_at})"
        )

        db.session.delete(ticket)


    db.session.commit()


    print(
        f"Successfully deleted {len(old_tickets)} ticket(s)."
    )

    print(
        f"Ticket {TARGET_TICKET_NUMBER} was kept."
    )
