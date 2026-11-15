from __future__ import annotations

"""
Export real helpdesk tickets as JSONL records for future AI training.

Run from backend:
    python export_training_data.py

By default, the script exports tickets that have a manual priority decision
made by an IT Support agent. Use --all (or -all) to export every ticket, including
unlabeled tickets.

The export contains:
    - ticket title and description
    - ticket category/status
    - latest AI severity + confidence + model version
    - all AI predictions for the ticket
    - IT Support agent comments
    - manual agent priority history
    - the final agent priority used as the training label

Usernames, email addresses, IP addresses, password data, and attachments are
intentionally excluded from the training dataset.
"""

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path
from datetime import datetime, timezone

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import select  # noqa: E402

from extensions import db  # noqa: E402
from models import Ticket, Comment, TicketHistory, AIPrediction, User  # noqa: E402


AGENT_ROLES = {"IT Support", "Administrator"}

DEFAULT_OUTPUT = (
    BACKEND_DIR
    / "ai"
    / "data"
    / "generated"
    / "ticket_training_export.jsonl"
)


def iso_datetime(value) -> str | None:
    """Return a consistent UTC ISO timestamp, or None."""
    if value is None:
        return None

    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)

    return value.astimezone(timezone.utc).isoformat()


def normalize_priority(value) -> str | None:
    """Normalize the project's supported priority labels."""
    if value is None:
        return None

    priority = str(value).strip().capitalize()

    if priority in {"Low", "Medium", "High", "Critical"}:
        return priority

    return None


def get_agent_priority_history(ticket: Ticket) -> list[dict]:
    """
    Return manual priority DECISIONS made by IT Support agents or Administrators.

    A decision is either a change ("Priority Changed") or an explicit
    confirmation that the AI-created priority is correct ("Priority Confirmed").
    Counting confirmations matters: without them only disagreements are ever
    exported, so the AI's real accuracy can never be measured.

    This intentionally uses TicketHistory instead of the current ticket
    priority so we can distinguish the AI-created priority from a later
    human decision.
    """
    rows = (
        db.session.execute(
            select(TicketHistory, User)
            .join(
                User,
                TicketHistory.user_id == User.id,
                isouter=True,
            )
            .where(
                TicketHistory.ticket_id == ticket.id,
                TicketHistory.action.in_(
                    (
                        "Priority Changed",
                        "Priority Confirmed",
                        "AI Feedback Correct",
                        "AI Feedback Incorrect"
                    )
                ),
            )
            .order_by(
                TicketHistory.created_at.asc(),
                TicketHistory.id.asc(),
            )
        )
        .all()
    )

    history = []

    for item, user in rows:
        role_name = (
            user.role.name
            if user is not None and user.role is not None
            else None
        )

        if role_name not in AGENT_ROLES:
            continue

        old_priority = normalize_priority(item.old_value)
        new_priority = normalize_priority(item.new_value)

        history.append(
            {
                "old_priority": old_priority,
                "new_priority": new_priority,
                "created_at": iso_datetime(item.created_at),
                "actor_role": role_name,
                "decision": (
                    "confirmed"
                    if item.action in {
                        "Priority Confirmed",
                        "AI Feedback Correct"
                    }
                    else (
                        "incorrect"
                        if item.action == "AI Feedback Incorrect"
                        else "changed"
                    )
                ),
            }
        )

    return history


def get_agent_comments(ticket: Ticket) -> list[dict]:
    """
    Return comments written by IT Support agents or Administrators acting on tickets.

    Comment text is kept because it can contain useful troubleshooting
    language and human feedback for later dataset analysis.
    """
    comments = []

    ordered_comments = sorted(
        ticket.comments,
        key=lambda item: (
            item.created_at or datetime.min.replace(tzinfo=timezone.utc),
            item.id,
        ),
    )

    for comment in ordered_comments:
        user = comment.user

        role_name = (
            user.role.name
            if user is not None and user.role is not None
            else None
        )

        if role_name not in AGENT_ROLES:
            continue

        message = str(comment.message or "").strip()

        if not message:
            continue

        comments.append(
            {
                "message": message,
                "created_at": iso_datetime(comment.created_at),
                "actor_role": role_name,
            }
        )

    return comments


def get_ai_predictions(ticket: Ticket) -> list[dict]:
    """Return all stored AI predictions, oldest to newest."""
    predictions = sorted(
        ticket.ai_predictions,
        key=lambda item: (
            item.created_at or datetime.min.replace(tzinfo=timezone.utc),
            item.id,
        ),
    )

    # Older tickets may hold duplicate rows from a double-prediction bug
    # (identical result stored twice). Keep one of each identical result.
    unique = []
    seen = set()

    for item in predictions:
        key = (
            item.predicted_severity,
            item.confidence_score,
            item.model_version,
        )

        if key in seen:
            continue

        seen.add(key)
        unique.append(item)

    predictions = unique

    return [
        {
            "priority": normalize_priority(item.predicted_severity),
            "confidence": (
                float(item.confidence_score)
                if item.confidence_score is not None
                else None
            ),
            "model_version": item.model_version,
            "created_at": iso_datetime(item.created_at),
        }
        for item in predictions
    ]


def build_training_record(ticket: Ticket) -> dict:
    """
    Build one ticket-level training record.

    agent_priority is the final priority an IT Support agent or Administrator
    set or confirmed. This is the preferred label for supervised training.

    training_text deliberately excludes agent comments so post-decision
    information cannot leak the answer into a model trained to predict
    priority at ticket creation time.
    """
    agent_comments = get_agent_comments(ticket)
    ai_predictions = get_ai_predictions(ticket)
    priority_history = get_agent_priority_history(ticket)

    latest_ai = ai_predictions[-1] if ai_predictions else None
    final_agent_priority = (
        priority_history[-1]["new_priority"]
        if priority_history
        else None
    )

    training_text = (
        f"Title: {ticket.title}\n"
        f"Description: {ticket.description}"
    ).strip()

    return {
        "ticket_number": ticket.ticket_number,
        "title": ticket.title,
        "description": ticket.description,
        "category": ticket.category,
        "training_text": training_text,
        "ai": {
            "priority": latest_ai["priority"] if latest_ai else None,
            "confidence": latest_ai["confidence"] if latest_ai else None,
            "model_version": (
                latest_ai["model_version"]
                if latest_ai
                else None
            ),
            "predictions": ai_predictions,
        },
        "agent_feedback": {
            "priority": final_agent_priority,
            "priority_history": priority_history,
            "comments": agent_comments,
        },
        "label": final_agent_priority,
        "decision": (
            priority_history[-1]["decision"]
            if priority_history
            else None
        ),
        "ai_agreed": (
            final_agent_priority == latest_ai["priority"]
            if final_agent_priority is not None and latest_ai
            else None
        ),
        "eligible_for_training": final_agent_priority is not None,
        "created_at": iso_datetime(ticket.created_at),
        "updated_at": iso_datetime(ticket.updated_at),
        "status": ticket.status,
    }


def export_training_data(
    output_path: Path,
    labeled_only: bool,
) -> tuple[int, int]:
    """
    Export the ticket dataset.

    Returns:
        (written_records, skipped_unlabeled_records)
    """
    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    tickets = (
        db.session.execute(
            select(Ticket).order_by(
                Ticket.created_at.asc(),
                Ticket.id.asc(),
            )
        )
        .scalars()
        .all()
    )

    written = 0
    skipped = 0

    # Write to a temporary file in the same directory, then replace the
    # previous export atomically so readers never see a partially-written JSONL.
    temp_path = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            dir=output_path.parent,
            prefix=f".{output_path.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            temp_path = Path(handle.name)

            for ticket in tickets:
                record = build_training_record(ticket)

                if labeled_only and not record["eligible_for_training"]:
                    skipped += 1
                    continue

                handle.write(
                    json.dumps(
                        record,
                        ensure_ascii=False,
                    )
                    + "\n"
                )

                written += 1

        # The app runs as UID/GID 10001. Keep the export private to its owner
        # and group while allowing group read access in the generated directory.
        os.chmod(temp_path, 0o640)
        os.replace(temp_path, output_path)
        temp_path = None
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)

    return written, skipped


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Export helpdesk tickets for AI training."
    )

    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=(
            "Output JSONL path. "
            f"Default: {DEFAULT_OUTPUT}"
        ),
    )

    parser.add_argument(
        "--all",
        "-all",
        action="store_true",
        help=(
            "Export all tickets. Without this flag, only tickets with an "
            "IT Support manual priority label are exported."
        ),
    )

    args = parser.parse_args()

    # Import the Flask application only for the command-line entry point.
    # This keeps export_training_data safe to import from request handlers.
    from app import create_app

    app = create_app()

    with app.app_context():
        written, skipped = export_training_data(
            output_path=args.output,
            labeled_only=not args.all,
        )

    print()
    print("=== TRAINING DATA EXPORT ===")
    print(f"Output:   {args.output.resolve()}")
    print(f"Records:  {written:,}")

    if not args.all:
        print(f"Skipped:  {skipped:,} unlabeled tickets")
        print(
            "Only tickets with an IT Support manual priority decision "
            "were included."
        )
    else:
        print(
            "All tickets were exported; unlabeled records have "
            "eligible_for_training=false."
        )

    print()
    print("Note: agent comments are stored as feedback but are excluded")
    print("from training_text to avoid post-decision label leakage.")


if __name__ == "__main__":
    main()
