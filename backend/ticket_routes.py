from io import BytesIO
from pathlib import Path
import secrets
import string
import re

from datetime import (
    datetime,
    timezone,
    timedelta
)

from flask import (
    Blueprint,
    jsonify,
    request,
    send_file,
    current_app
)

from sqlalchemy import select, or_

from werkzeug.utils import secure_filename

from extensions import db

from auth import get_user_from_session
from audit_utils import create_audit_log

from models import (
    User,
    Role,
    Ticket,
    Comment,
    Attachment,
    TicketHistory,
    AIPrediction
)


try:
    from ai.severity_model import REVIEW_CONFIDENCE_THRESHOLD
except Exception:  # AI package unavailable: the helpdesk must still work
    REVIEW_CONFIDENCE_THRESHOLD = 0.65


def _as_utc(value):
    """SQLite returns naive datetimes; treat them as UTC so they can be compared."""
    if value is None:
        return None

    return (
        value
        if value.tzinfo is not None
        else value.replace(tzinfo=timezone.utc)
    )


LATE_AI_ASSESSMENT_ACTION = "AI Assessment Added Later"


def mark_late_ai_assessment(ticket, user, ai_result):
    """
    Remember that the FIRST assessment of this ticket was generated after it was
    created (older ticket, or the AI was unavailable at creation). In that case
    the ticket's current priority was not chosen by the AI.
    """
    db.session.add(
        TicketHistory(
            ticket_id=ticket.id,
            user_id=user.id,
            action=LATE_AI_ASSESSMENT_ACTION,
            old_value=ticket.priority,
            new_value=ai_result.get("severity")
        )
    )


def ai_set_initial_priority(ticket):
    """
    True when the first AI prediction was made at ticket creation, i.e. the AI
    chose the ticket's initial priority. False when the assessment was generated
    later (older ticket, or the AI was unavailable at creation and the priority
    fell back to a default). None when there is no prediction.
    """
    if not ticket.ai_predictions:
        return None

    if any(
        item.action == LATE_AI_ASSESSMENT_ACTION
        for item in ticket.history
    ):
        return False

    first = min(
        ticket.ai_predictions,
        key=lambda item: (
            _as_utc(item.created_at)
            or datetime.max.replace(tzinfo=timezone.utc),
            item.id
        )
    )

    created = _as_utc(ticket.created_at)
    assessed = _as_utc(first.created_at)

    if created is None or assessed is None:
        return True

    return abs((assessed - created).total_seconds()) <= 120


def ai_review_needed(ticket, confidence):
    """Same definition of needsReview as the AI module (low confidence or unreadable text)."""
    try:
        from ai.severity_model import review_needed

        return bool(
            review_needed(
                ticket.title,
                ticket.description,
                confidence
            )
        )
    except Exception:
        return (
            confidence is None
            or confidence < REVIEW_CONFIDENCE_THRESHOLD
        )


def ai_safety_hazard(ticket):
    """True if the ticket text describes a physical hazard (fire, smoke, shock...)."""
    try:
        from ai.severity_model import has_safety_hazard

        return bool(
            has_safety_hazard(
                ticket.title,
                ticket.description
            )
        )
    except Exception:
        return False


def record_ai_severity(ticket):
    """
    Run the existing AI severity pipeline and persist its result.

    The ticket priority is assigned by the caller from the returned AI
    severity. AI failures are isolated so ticket creation can still continue.
    """
    try:
        from ai.severity_model import predict_severity

        result = predict_severity(ticket.title, ticket.description)

        severity = str(
            result.get("severity", "")
        ).strip().capitalize()

        if severity not in {
            "Low",
            "Medium",
            "High",
            "Critical"
        }:
            raise ValueError(
                "AI returned an invalid severity."
            )

        # Link the prediction through the relationship, not just the FK.
        # This also updates ticket.ai_predictions if the collection was already loaded.
        prediction = AIPrediction(
            ticket=ticket,
            predicted_severity=severity,
            confidence_score=result["confidence"],
            model_version=result["modelVersion"][:50]
        )
        db.session.add(prediction)

        result["severity"] = severity
        return result

    except Exception:
        current_app.logger.exception(
            "AI severity prediction failed for ticket %s",
            getattr(ticket, "ticket_number", "?")
        )

        return None


tickets_bp = Blueprint(
    "tickets",
    __name__,
    url_prefix="/api/tickets"
)


# =========================================================
# FILE SETTINGS
# =========================================================

MAX_FILE_SIZE = 5 * 1024 * 1024

MAX_COMMENT_LENGTH = 1000

MAX_TITLE_LENGTH = 100

MAX_DESCRIPTION_LENGTH = 2000

ALLOWED_CATEGORIES = {
    "hardware": "Hardware",
    "software": "Software",
    "network": "Network",
    "account": "Account & Access",
    "security": "Security",
    "other": "Other"
}


# =========================================================
# DISPLAY TIMEZONE
# =========================================================

BAHRAIN_TIMEZONE = timezone(
    timedelta(hours=3)
)


def to_bahrain_time(value):

    if value is None:
        return None

    # SQLite may return timezone-aware values as naive
    # datetimes. Our application stores these timestamps as UTC.
    if value.tzinfo is None:
        value = value.replace(
            tzinfo=timezone.utc
        )

    return value.astimezone(
        BAHRAIN_TIMEZONE
    )


def format_bahrain_datetime(
    value,
    format_string="%d %b %Y, %H:%M"
):

    local_value = to_bahrain_time(
        value
    )

    if local_value is None:
        return None

    return local_value.strftime(
        format_string
    )


def serialize_datetime(value):

    local_value = to_bahrain_time(
        value
    )

    if local_value is None:
        return None

    return local_value.isoformat()


def normalize_category(value):

    category = str(
        value or ""
    ).strip().lower()

    return ALLOWED_CATEGORIES.get(
        category
    )


ALLOWED_EXTENSIONS = {
    "png",
    "jpg",
    "jpeg",
    "pdf",
    "txt",
    "doc",
    "docx"
}


ALLOWED_MIME_TYPES = {

    "png": {
        "image/png"
    },

    "jpg": {
        "image/jpeg"
    },

    "jpeg": {
        "image/jpeg"
    },

    "pdf": {
        "application/pdf"
    },

    "txt": {
        "text/plain"
    },

    "doc": {
        "application/msword"
    },

    "docx": {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    }

}


# =========================================================
# AUTHORIZATION HELPERS
# =========================================================

def get_current_user():

    user = get_user_from_session()

    return user


def _priority_change_audit_details(
    ticket,
    old_priority,
    new_priority,
    user
):
    """Describe a manual priority change, including the original AI result."""
    latest_ai_prediction = None

    if ticket.ai_predictions:
        latest_ai_prediction = max(
            ticket.ai_predictions,
            key=lambda item: (
                item.created_at or datetime.min.replace(
                    tzinfo=timezone.utc
                ),
                item.id
            )
        )

    details = (
        f"Ticket '{ticket.ticket_number}' priority changed "
        f"from '{old_priority}' to '{new_priority}'."
    )

    if latest_ai_prediction:
        ai_severity = latest_ai_prediction.predicted_severity
        confidence = latest_ai_prediction.confidence_score
        confidence_text = (
            f"{float(confidence):.2%}"
            if isinstance(confidence, (int, float))
            else "Unavailable"
        )

        details += (
            f" Original AI severity: '{ai_severity}' "
            f"with {confidence_text} confidence."
            f" AI override: {'Yes' if new_priority != ai_severity else 'No'}."
        )
    else:
        details += " No stored AI severity prediction was available."

    return details


def _priority_confirm_audit_details(
    ticket,
    priority
):
    """Describe a staff confirmation of the current priority versus the AI result."""
    details = (
        f"Ticket '{ticket.ticket_number}' priority '{priority}' "
        "confirmed by staff."
    )

    if ticket.ai_predictions:
        latest = max(
            ticket.ai_predictions,
            key=lambda item: (
                item.created_at or datetime.min.replace(
                    tzinfo=timezone.utc
                ),
                item.id
            )
        )

        details += (
            f" Original AI severity: '{latest.predicted_severity}'."
            f" AI agreed: "
            f"{'Yes' if latest.predicted_severity == priority else 'No'}."
        )

    return details


def has_permission(user, permission_name):

    return any(
        permission.name == permission_name
        for permission in user.role.permissions
    )


def can_access_ticket(user, ticket):

    # Administrator / users with view_all
    if has_permission(
        user,
        "tickets.view_all"
    ):

        return True


    # Ticket creator
    if ticket.user_id == user.id:

        return True


    # Assigned IT support agent
    if (
        ticket.assigned_agent_id is not None
        and ticket.assigned_agent_id == user.id
    ):

        return True


    return False


# =========================================================
# SECURE TICKET NUMBER
# =========================================================

TICKET_ID_LENGTH = 6

TICKET_ID_CHARACTERS = (
    string.ascii_uppercase +
    string.digits
)


def generate_ticket_number():

    for _ in range(10):

        random_part = "".join(
            secrets.choice(
                TICKET_ID_CHARACTERS
            )
            for _ in range(TICKET_ID_LENGTH)
        )


        ticket_number = (
            f"TKT-{random_part}"
        )


        existing_ticket = db.session.scalar(
            select(Ticket.id).where(
                Ticket.ticket_number ==
                ticket_number
            )
        )


        if existing_ticket is None:

            return ticket_number


    raise RuntimeError(
        "Unable to generate a unique ticket number."
    )


# =========================================================
# TICKET NUMBER VALIDATION
# =========================================================

TICKET_NUMBER_PATTERN = re.compile(
    r"^TKT-[A-Z0-9]{6}$"
)


def validate_ticket_number(ticket_number):

    return bool(
        TICKET_NUMBER_PATTERN.fullmatch(
            ticket_number
        )
    )


# =========================================================
# FILE VALIDATION
# =========================================================

def process_uploaded_file(file):

    if file is None:

        return None


    if not file.filename:

        return None


    safe_name = secure_filename(
        file.filename
    )


    if not safe_name:

        raise ValueError(
            "Invalid filename."
        )


    extension = Path(
        safe_name
    ).suffix.lower().lstrip(".")


    if extension not in ALLOWED_EXTENSIONS:

        raise ValueError(
            "File type is not allowed."
        )


    mime_type = (
        file.mimetype or ""
    ).lower()


    expected_mime_types = (
        ALLOWED_MIME_TYPES[
            extension
        ]
    )


    if mime_type not in expected_mime_types:

        raise ValueError(
            "File MIME type does not match the selected file type."
        )


    file_data = file.read()


    if len(file_data) > MAX_FILE_SIZE:

        raise ValueError(
            "File is too large. Maximum size is 5MB."
        )


    if not file_data:

        raise ValueError(
            "The uploaded file is empty."
        )


    return {

        "original_filename":
            file.filename,

        "stored_filename":
            secrets.token_hex(16),

        "mime_type":
            mime_type,

        "file_size":
            len(file_data),

        "file_data":
            file_data

    }


# =========================================================
# SERIALIZATION
# =========================================================

def serialize_ticket(ticket, viewer=None):

    attachment_data = None


    if ticket.attachments:

        attachment = ticket.attachments[0]


        attachment_data = {

            "id":
                attachment.id,

            "name":
                attachment.original_filename,

            "type":
                attachment.mime_type,

            "size":
                attachment.file_size,

            "url":
                (
                    f"/api/tickets/"
                    f"{ticket.ticket_number}/"
                    f"attachments/"
                    f"{attachment.id}"
                ),

            "downloadUrl":
                (
                    f"/api/tickets/"
                    f"{ticket.ticket_number}/"
                    f"attachments/"
                    f"{attachment.id}"
                    f"?download=1"
                )

        }


    comments = []


    for comment in ticket.comments:

        comments.append({

            "author":
                comment.user.username,

            "time":
                comment.created_at.strftime(
                    "%d %b %Y, %H:%M"
                ),

            "message":
                comment.message

        })


    history = []


    # The relationship has no ORDER BY, so sort explicitly:
    # the activity feed must be chronological.
    for item in sorted(
        ticket.history,
        key=lambda h: (
            h.created_at,
            h.id
        )
    ):

        history.append({

            "action":
                item.action,

            "oldValue":
                (
                    "Resolved"
                    if item.action == "Status Changed"
                    and item.old_value == "Closed"
                    else item.old_value
                ),

            "newValue":
                (
                    "Resolved"
                    if item.action == "Status Changed"
                    and item.new_value == "Closed"
                    else item.new_value
                ),

            "time":
                format_bahrain_datetime(
                    item.created_at
                ),

            "user":
                (
                    item.user.username
                    if item.user
                    else "System"
                )

        })


    latest_ai_prediction = None


    if ticket.ai_predictions:

        prediction = max(
            ticket.ai_predictions,
            key=lambda item: (
                item.created_at or datetime.min.replace(
                    tzinfo=timezone.utc
                ),
                item.id
            )
        )


        latest_ai_prediction = {

            "severity":
                prediction.predicted_severity,

            "confidence":
                prediction.confidence_score,

            "modelVersion":
                prediction.model_version,

            "needsReview":
                ai_review_needed(
                    ticket,
                    prediction.confidence_score
                ),

            "safetyHazard":
                ai_safety_hazard(
                    ticket
                )

        }


    response = {

        "id":
            ticket.ticket_number,

        "title":
            ticket.title,

        "description":
            ticket.description,

        "category":
            ticket.category,

        "priority":
            ticket.priority,

        "status":
            (
                "Resolved"
                if ticket.status == "Closed"
                else ticket.status
            ),

        "isClosed":
            ticket.status == "Closed",

        "date":
            format_bahrain_datetime(
                ticket.created_at,
                "%d %b %Y"
            ),

        "createdAt":
            serialize_datetime(
                ticket.created_at
            ),

        "updatedAt":
            serialize_datetime(
                ticket.updated_at
            ),

        "creator":
            ticket.creator.username,

        "creatorEmail":
            ticket.creator.email,

        "creatorId":
            ticket.user_id,

        "creatorRole":
            (
                ticket.creator.role.name
                if ticket.creator.role
                else "Employee"
            ),

        "creatorOffice":
            (
                ticket.creator.office_name
                if ticket.creator.office_name
                else "Not assigned yet"
            ),

        "creatorOfficeLocation":
            (
                ticket.creator.office_location
                if ticket.creator.office_location
                else None
            ),

        "creatorPhone":
            (
                ticket.creator.phone_number
                if ticket.creator.phone_number
                else None
            ),

        "assignedAgent":
            (
                ticket.assigned_agent.username
                if ticket.assigned_agent
                else "Not Assigned"
            ),

        "assignedAgentId":
            ticket.assigned_agent_id,

        "slaDeadline":
            serialize_datetime(
                ticket.sla_deadline
            ),

        "firstResponseAt":
            serialize_datetime(
                ticket.first_response_at
            ),

        "resolvedAt":
            serialize_datetime(
                ticket.resolved_at
            ),

        "attachment":
            attachment_data,

        "comments":
            comments,

        "history":
            history

    }

    if (
        viewer is not None
        and has_permission(viewer, "ai.view")
    ):
        response["aiPrediction"] = latest_ai_prediction

        response["priorityReviewed"] = any(
            item.action in {
                "Priority Confirmed",
                "AI Feedback Correct",
                "AI Feedback Incorrect"
            }
            for item in ticket.history
        )

        response["canConfirmPriority"] = bool(
            latest_ai_prediction is not None
            and has_permission(
                viewer,
                "tickets.update"
            )
        )

        # Lets the panel offer "Run AI assessment" when no assessment exists.
        response["canRunAIAssessment"] = bool(
            has_permission(
                viewer,
                "tickets.update"
            )
        )

        # False when the current priority was NOT chosen by the AI.
        response["aiSetInitialPriority"] = ai_set_initial_priority(
            ticket
        )

    return response


# =========================================================
# GET ALL ACCESSIBLE TICKETS
# =========================================================

@tickets_bp.route(
    "",
    methods=["GET"]
)
def get_tickets():

    user = get_current_user()


    if user is None:

        return jsonify({
            "success": False,
            "message": "Authentication required."
        }), 401


    if has_permission(
        user,
        "tickets.view_all"
    ):

        tickets = db.session.scalars(
            select(Ticket)
            .order_by(
                Ticket.created_at.desc()
            )
        ).all()

    else:

        tickets = db.session.scalars(
            select(Ticket)
            .where(
                Ticket.user_id == user.id
            )
            .order_by(
                Ticket.created_at.desc()
            )
        ).all()


    return jsonify({

        "success":
            True,

        "tickets":
            [
                serialize_ticket(ticket, user)
                for ticket in tickets
            ]

    }), 200


# =========================================================
# CREATE TICKET
# =========================================================

@tickets_bp.route(
    "",
    methods=["POST"]
)
def create_ticket():

    user = get_current_user()


    if user is None:

        return jsonify({
            "success": False,
            "message": "Authentication required."
        }), 401


    if not has_permission(
        user,
        "tickets.create"
    ):

        return jsonify({
            "success": False,
            "message": "You do not have permission to create tickets."
        }), 403


    title = (
        request.form.get(
            "title",
            ""
        )
        .strip()
    )


    category_input = (
        request.form.get(
            "category",
            ""
        )
    )


    category = normalize_category(
        category_input
    )


    description = (
        request.form.get(
            "description",
            ""
        )
        .strip()
    )


    if not title:

        return jsonify({
            "success": False,
            "message": "Ticket title is required."
        }), 400


    if len(title) > MAX_TITLE_LENGTH:

        return jsonify({
            "success": False,
            "message": (
                "Ticket title cannot exceed "
                f"{MAX_TITLE_LENGTH} characters."
            )
        }), 400


    if not category:

        return jsonify({
            "success": False,
            "message": "Invalid ticket category."
        }), 400


    if not description:

        return jsonify({
            "success": False,
            "message": "Ticket description is required."
        }), 400


    if len(description) > MAX_DESCRIPTION_LENGTH:

        return jsonify({
            "success": False,
            "message": (
                "Ticket description cannot exceed "
                f"{MAX_DESCRIPTION_LENGTH} characters."
            )
        }), 400


    uploaded_file = None


    try:

        uploaded_file = process_uploaded_file(
            request.files.get(
                "attachment"
            )
        )

    except ValueError as error:

        return jsonify({
            "success": False,
            "message": str(error)
        }), 400


    ticket = Ticket(

        ticket_number=
            generate_ticket_number(),

        title=
            title,

        description=
            description,

        category=
            category,

        priority=
            "Medium",

        status=
            "Open",

        user_id=
            user.id

    )


    db.session.add(
        ticket
    )


    db.session.flush()


    # -----------------------------------------------------
    # AI SEVERITY / INITIAL PRIORITY
    # -----------------------------------------------------

    ai_result = record_ai_severity(
        ticket
    )

    if ai_result is not None:

        ticket.priority = (
            ai_result["severity"]
        )

        confidence = ai_result.get(
            "confidence"
        )

        confidence_text = (
            f"{float(confidence):.2%}"
            if isinstance(confidence, (int, float))
            else "Unavailable"
        )

        model_severity = ai_result.get(
            "modelSeverity"
        ) or ai_result["severity"]

        rule_name = ai_result.get(
            "ruleName"
        ) or "None"

        create_audit_log(
            None,
            "AI Severity Suggested",
            (
                f"Ticket '{ticket.ticket_number}' AI severity: "
                f"'{ai_result['severity']}'. "
                f"Model severity: '{model_severity}'. "
                f"Confidence: {confidence_text}. "
                f"Rule: '{rule_name}'. "
                f"Needs review: "
                f"{'Yes' if ai_result.get('needsReview') else 'No'}. "
                f"Safety hazard: "
                f"{'Yes' if ai_result.get('safetyHazard') else 'No'}. "
                f"Model: '{ai_result.get('modelVersion', 'Unknown')}'. "
                f"Rubric: '{ai_result.get('rubricVersion', 'Unknown')}'. "
                f"Initial priority set to '{ticket.priority}'."
            )
        )

    else:

        ticket.priority = "Medium"

        create_audit_log(
            None,
            "AI Severity Prediction Failed",
            (
                f"AI severity prediction failed for ticket "
                f"'{ticket.ticket_number}'. "
                "Initial priority defaulted to 'Medium'."
            )
        )


    # -----------------------------------------------------
    # ATTACHMENT
    # -----------------------------------------------------

    if uploaded_file:

        attachment = Attachment(

            ticket_id=
                ticket.id,

            original_filename=
                uploaded_file[
                    "original_filename"
                ],

            stored_filename=
                uploaded_file[
                    "stored_filename"
                ],

            mime_type=
                uploaded_file[
                    "mime_type"
                ],

            file_size=
                uploaded_file[
                    "file_size"
                ],

            file_data=
                uploaded_file[
                    "file_data"
                ]

        )


        db.session.add(
            attachment
        )


    # -----------------------------------------------------
    # HISTORY
    # -----------------------------------------------------

    history = TicketHistory(

        ticket_id=
            ticket.id,

        user_id=
            user.id,

        action=
            "Ticket Created",

        old_value=
            None,

        new_value=
            "Open"

    )


    db.session.add(
        history
    )


    create_audit_log(
        user,
        "Ticket Created",
        (
            f"Created ticket '{ticket.ticket_number}' "
            f"in category '{ticket.category}' with initial priority "
            f"'{ticket.priority}'."
        )
    )


    if uploaded_file:

        create_audit_log(
            user,
            "Attachment Uploaded",
            (
                f"Attachment uploaded to ticket "
                f"'{ticket.ticket_number}'."
            )
        )


    db.session.commit()


    return jsonify({

        "success":
            True,

        "message":
            "Ticket created successfully.",

        "ticket":
            serialize_ticket(ticket, user)

    }), 201


# =========================================================
# GET IT SUPPORT STAFF
# =========================================================

@tickets_bp.route(
    "/agents",
    methods=["GET"]
)
def get_support_agents():

    user = get_current_user()


    if user is None:

        return jsonify({
            "success": False,
            "message": "Authentication required."
        }), 401


    if not has_permission(
        user,
        "tickets.assign"
    ):

        return jsonify({
            "success": False,
            "message": "You do not have permission to view support agents."
        }), 403


    agents = db.session.scalars(
        select(User)
        .where(
            User.is_active.is_(True),
            User.role.has(
                or_(
                    Role.name == "IT Support",
                    Role.name == "Administrator"
                )
            )
        )
        .order_by(
            User.username.asc()
        )
    ).all()


    return jsonify({

        "success":
            True,

        "agents":
            [
                {
                    "id":
                        agent.id,

                    "username":
                        agent.username,

                    "email":
                        agent.email
                }

                for agent in agents
            ]

    }), 200


# =========================================================
# GET SINGLE TICKET
# =========================================================

@tickets_bp.route(
    "/<ticket_number>",
    methods=["GET"]
)
def get_ticket(
    ticket_number
):

    # Validate ticket number format
    if not validate_ticket_number(
        ticket_number
    ):

        return jsonify({
            "success": False,
            "message": "Invalid ticket number."
        }), 400


    user = get_current_user()


    if user is None:

        return jsonify({
            "success": False,
            "message": "Authentication required."
        }), 401


    ticket = db.session.scalar(
        select(Ticket).where(
            Ticket.ticket_number ==
            ticket_number
        )
    )


    if ticket is None:

        return jsonify({
            "success": False,
            "message": "Ticket not found."
        }), 404


    # Opening an Open ticket as IT Support or an Administrator
    # automatically claims it when it is unassigned, then starts
    # the work. Existing assignments are preserved.
    if (
        user.role is not None
        and user.role.name in {
            "IT Support",
            "Administrator"
        }
        and ticket.status == "Open"
    ):

        changed = False


        if ticket.assigned_agent_id is None:

            ticket.assigned_agent_id = user.id

            db.session.add(
                TicketHistory(
                    ticket_id=
                        ticket.id,

                    user_id=
                        user.id,

                    action=
                        "Assignment Changed",

                    old_value=
                        "Not Assigned",

                    new_value=
                        user.username
                )
            )

            create_audit_log(
                user,
                "Ticket Assignment Changed",
                (
                    f"Ticket '{ticket.ticket_number}' automatically assigned "
                    f"from 'Not Assigned' to '{user.username}'."
                )
            )

            changed = True


        if ticket.assigned_agent_id == user.id:

            ticket.status = "In Progress"

            if ticket.first_response_at is None:

                ticket.first_response_at = datetime.now(
                    timezone.utc
                )

            db.session.add(
                TicketHistory(
                    ticket_id=
                        ticket.id,

                    user_id=
                        user.id,

                    action=
                        "Status Changed",

                    old_value=
                        "Open",

                    new_value=
                        "In Progress"
                )
            )

            create_audit_log(
                user,
                "Ticket Status Changed",
                (
                    f"Ticket '{ticket.ticket_number}' status changed "
                    f"from 'Open' to 'In Progress'."
                )
            )

            changed = True


        if changed:

            ticket.updated_at = datetime.now(
                timezone.utc
            )

            db.session.commit()


    if not can_access_ticket(
        user,
        ticket
    ):

        return jsonify({
            "success": False,
            "message": "You do not have access to this ticket."
        }), 403


    # Older tickets may predate automatic AI assessment. Generate their
    # first prediction automatically when an authorized support user views
    # the ticket, without changing the existing staff priority.
    if (
        has_permission(
            user,
            "ai.view"
        )
        and not ticket.ai_predictions
    ):

        ai_result = record_ai_severity(
            ticket
        )

        if ai_result is not None:

            mark_late_ai_assessment(
                ticket,
                user,
                ai_result
            )

            create_audit_log(
                user,
                "AI Severity Assessed",
                (
                    f"Automatic AI assessment generated for ticket "
                    f"'{ticket.ticket_number}'. "
                    f"AI severity: '{ai_result.get('severity', 'Unknown')}'. "
                    f"Confidence: "
                    f"{float(ai_result.get('confidence')):.2%}."
                    if isinstance(
                        ai_result.get("confidence"),
                        (int, float)
                    )
                    else
                    f"Automatic AI assessment generated for ticket "
                    f"'{ticket.ticket_number}'."
                )
            )

            db.session.commit()


    return jsonify({

        "success":
            True,

        "ticket":
            serialize_ticket(ticket, user)

    }), 200

# =========================================================
# RUN AI SEVERITY ASSESSMENT
# =========================================================

@tickets_bp.route(
    "/<ticket_number>/ai-assess",
    methods=["POST"]
)
def run_ai_assessment(
    ticket_number
):

    if not validate_ticket_number(
        ticket_number
    ):

        return jsonify({
            "success": False,
            "message": "Invalid ticket number."
        }), 400


    user = get_current_user()


    if user is None:

        return jsonify({
            "success": False,
            "message": "Authentication required."
        }), 401


    if (
        not has_permission(
            user,
            "ai.view"
        )
        or
        not has_permission(
            user,
            "tickets.update"
        )
    ):

        return jsonify({
            "success": False,
            "message": "You do not have permission to run an AI assessment."
        }), 403


    ticket = db.session.scalar(
        select(Ticket).where(
            Ticket.ticket_number ==
            ticket_number
        )
    )


    if ticket is None:

        return jsonify({
            "success": False,
            "message": "Ticket not found."
        }), 404


    first_assessment = not ticket.ai_predictions


    ai_result = record_ai_severity(
        ticket
    )


    if ai_result is None:

        db.session.rollback()

        create_audit_log(
            user,
            "AI Severity Assessment Failed",
            (
                f"AI severity assessment failed for ticket "
                f"'{ticket.ticket_number}'."
            )
        )

        db.session.commit()

        return jsonify({
            "success": False,
            "message": (
                "The AI assessment could not be generated. "
                "Make sure the AI model is available."
            )
        }), 503


    if first_assessment:

        mark_late_ai_assessment(
            ticket,
            user,
            ai_result
        )


    ticket.updated_at = datetime.now(
        timezone.utc
    )


    confidence = ai_result.get(
        "confidence"
    )

    confidence_text = (
        f"{float(confidence):.2%}"
        if isinstance(confidence, (int, float))
        else "Unavailable"
    )

    create_audit_log(
        user,
        "AI Severity Assessed",
        (
            f"Ticket '{ticket.ticket_number}' AI severity: "
            f"'{ai_result.get('severity', 'Unknown')}'. "
            f"Confidence: {confidence_text}. "
            f"Needs review: "
            f"{'Yes' if ai_result.get('needsReview') else 'No'}."
        )
    )


    db.session.commit()


    return jsonify({

        "success":
            True,

        "message":
            "AI severity assessment generated.",

        "ticket":
            serialize_ticket(
                ticket,
                user
            )

    }), 200


# =========================================================
# RECORD AI STAFF FEEDBACK
# =========================================================

@tickets_bp.route(
    "/<ticket_number>/ai-feedback",
    methods=["POST"]
)
def record_ai_feedback(
    ticket_number
):

    if not validate_ticket_number(
        ticket_number
    ):

        return jsonify({
            "success": False,
            "message": "Invalid ticket number."
        }), 400


    user = get_current_user()


    if user is None:

        return jsonify({
            "success": False,
            "message": "Authentication required."
        }), 401


    if (
        not has_permission(
            user,
            "ai.view"
        )
        or
        not has_permission(
            user,
            "tickets.update"
        )
    ):

        return jsonify({
            "success": False,
            "message": "You do not have permission to provide AI feedback."
        }), 403


    data = request.get_json(
        silent=True
    )


    if not isinstance(
        data,
        dict
    ):

        return jsonify({
            "success": False,
            "message": "Invalid request."
        }), 400


    feedback = str(
        data.get(
            "feedback",
            ""
        )
    ).strip().lower()


    if feedback not in {
        "correct",
        "incorrect"
    }:

        return jsonify({
            "success": False,
            "message": "Feedback must be 'correct' or 'incorrect'."
        }), 400


    ticket = db.session.scalar(
        select(Ticket).where(
            Ticket.ticket_number ==
            ticket_number
        )
    )


    if ticket is None:

        return jsonify({
            "success": False,
            "message": "Ticket not found."
        }), 404


    latest_prediction = None

    if ticket.ai_predictions:

        latest_prediction = max(
            ticket.ai_predictions,
            key=lambda item: (
                item.created_at or datetime.min.replace(
                    tzinfo=timezone.utc
                ),
                item.id
            )
        )


    if latest_prediction is None:

        return jsonify({
            "success": False,
            "message": "Run an AI assessment before providing feedback."
        }), 400


    already_reviewed = any(
        item.action in {
            "Priority Confirmed",
            "AI Feedback Correct",
            "AI Feedback Incorrect"
        }
        for item in ticket.history
    )


    if already_reviewed:

        return jsonify({
            "success": False,
            "message": "AI feedback has already been recorded for this ticket."
        }), 409


    ai_priority = latest_prediction.predicted_severity


    if feedback == "correct":

        if ticket.priority != ai_priority:

            return jsonify({
                "success": False,
                "message": (
                    f"The current priority is '{ticket.priority}', "
                    f"but the AI predicted '{ai_priority}'. "
                    "Use Incorrect and record the staff priority instead."
                )
            }), 400


        db.session.add(
            TicketHistory(
                ticket_id=
                    ticket.id,

                user_id=
                    user.id,

                action=
                    "AI Feedback Correct",

                old_value=
                    ai_priority,

                new_value=
                    ticket.priority
            )
        )


        create_audit_log(
            user,
            "AI Feedback Correct",
            (
                f"Ticket '{ticket.ticket_number}' AI priority "
                f"'{ai_priority}' was confirmed as correct by staff."
            )
        )


    else:

        corrected_priority = str(
            data.get(
                "corrected_priority",
                ""
            )
        ).strip().capitalize()


        if corrected_priority not in {
            "Low",
            "Medium",
            "High",
            "Critical"
        }:

            return jsonify({
                "success": False,
                "message": "Choose a valid corrected priority."
            }), 400


        if corrected_priority == ai_priority:

            return jsonify({
                "success": False,
                "message": "The corrected priority must be different from the AI prediction."
            }), 400


        old_priority = ticket.priority

        # Closed tickets cannot be modified (see update_ticket). Staff can still
        # record that the AI was wrong and what the right priority was: that is
        # training feedback, not a change to the ticket.
        ticket_is_closed = ticket.status == "Closed"


        if (
            not ticket_is_closed
            and old_priority != corrected_priority
        ):

            ticket.priority = corrected_priority

            db.session.add(
                TicketHistory(
                    ticket_id=
                        ticket.id,

                    user_id=
                        user.id,

                    action=
                        "Priority Changed",

                    old_value=
                        old_priority,

                    new_value=
                        corrected_priority
                )
            )


        db.session.add(
            TicketHistory(
                ticket_id=
                    ticket.id,

                user_id=
                    user.id,

                action=
                    "AI Feedback Incorrect",

                old_value=
                    ai_priority,

                new_value=
                    corrected_priority
            )
        )


        create_audit_log(
            user,
            "AI Feedback Incorrect",
            (
                f"Ticket '{ticket.ticket_number}' AI priority "
                f"'{ai_priority}' was marked incorrect. "
                f"Staff priority: '{corrected_priority}'."
                + (
                    " The ticket is closed, so its priority was left unchanged."
                    if ticket_is_closed
                    else ""
                )
            )
        )


    if ticket.status != "Closed":

        ticket.updated_at = datetime.now(
            timezone.utc
        )


    db.session.commit()


    return jsonify({

        "success":
            True,

        "message":
            (
                "AI feedback recorded."
                if feedback == "correct"
                else "AI feedback and corrected priority recorded."
            ),

        "ticket":
            serialize_ticket(
                ticket,
                user
            )

    }), 200


# =========================================================
# UPDATE TICKET
# =========================================================

@tickets_bp.route(
    "/<ticket_number>",
    methods=["PATCH"]
)
def update_ticket(
    ticket_number
):

    # -----------------------------------------------------
    # VALIDATE TICKET NUMBER
    # -----------------------------------------------------

    if not validate_ticket_number(
        ticket_number
    ):

        return jsonify({
            "success": False,
            "message": "Invalid ticket number."
        }), 400


    # -----------------------------------------------------
    # AUTHENTICATION
    # -----------------------------------------------------

    user = get_current_user()


    if user is None:

        return jsonify({
            "success": False,
            "message": "Authentication required."
        }), 401


    # -----------------------------------------------------
    # REQUEST DATA
    # -----------------------------------------------------

    data = request.get_json(
        silent=True
    )


    if not isinstance(
        data,
        dict
    ):

        return jsonify({
            "success": False,
            "message": "Invalid request."
        }), 400


    allowed_fields = {
        "status",
        "category",
        "priority",
        "assigned_agent_id",
        "comment"
    }


    if not any(
        field in data
        for field in allowed_fields
    ):

        return jsonify({
            "success": False,
            "message": "No valid ticket fields were provided."
        }), 400


    # -----------------------------------------------------
    # FIND TICKET
    # -----------------------------------------------------

    ticket = db.session.scalar(
        select(Ticket).where(
            Ticket.ticket_number ==
            ticket_number
        )
    )


    if ticket is None:

        return jsonify({
            "success": False,
            "message": "Ticket not found."
        }), 404


    # -----------------------------------------------------
    # ACCESS CHECK
    # -----------------------------------------------------

    if not can_access_ticket(
        user,
        ticket
    ):

        return jsonify({
            "success": False,
            "message": "You do not have access to this ticket."
        }), 403


    # -----------------------------------------------------
    # CLOSED TICKET PROTECTION
    # -----------------------------------------------------
    # Closed tickets cannot receive communication or ordinary
    # metadata changes. IT Support / Administrators can only
    # reopen a closed ticket by moving it to In Progress.
    if ticket.status == "Closed":

        non_status_fields = {
            field
            for field in data
            if field != "status"
        }

        requested_status = str(
            data.get("status", "")
        ).strip()

        if non_status_fields:
            return jsonify({
                "success": False,
                "message": (
                    "Closed tickets cannot be modified or "
                    "receive further communication."
                )
            }), 409

        if requested_status not in {
            "Open",
            "In Progress",
            "Resolved"
        }:
            return jsonify({
                "success": False,
                "message": "Invalid ticket status."
            }), 400


    # -----------------------------------------------------
    # STATUS
    # -----------------------------------------------------

    if "status" in data:

        if not has_permission(
            user,
            "tickets.update"
        ):

            return jsonify({
                "success": False,
                "message": "You do not have permission to update tickets."
            }), 403


        requested_status = str(
            data.get(
                "status",
                ""
            )
        ).strip()


        allowed_statuses = {
            "Open",
            "In Progress",
            "Resolved"
        }


        if requested_status not in allowed_statuses:

            return jsonify({
                "success": False,
                "message": "Invalid ticket status."
            }), 400


        old_status = ticket.status

        old_display_status = (
            "Resolved"
            if old_status == "Closed"
            else old_status
        )

        # Selecting Resolved immediately completes the ticket internally.
        # The user-facing status remains Resolved.
        effective_status = (
            "Closed"
            if requested_status == "Resolved"
            else requested_status
        )


        # Any of the three visible states can be selected from
        # the ticket's "Submit as" menu. Reopening a resolved ticket
        # simply moves it back to Open or In Progress.
        new_display_status = requested_status


        if (
            requested_status == "Resolved"
            and old_display_status != "Resolved"
        ):

            resolution_note = str(
                data.get("comment", "")
                or ""
            ).strip()

            if not resolution_note:

                return jsonify({
                    "success": False,
                    "code": "RESOLUTION_NOTE_REQUIRED",
                    "message": (
                        "A resolution note is required before "
                        "marking the ticket as Resolved."
                    )
                }), 400


        if old_status != effective_status:

            ticket.status = effective_status


            history = TicketHistory(

                ticket_id=
                    ticket.id,

                user_id=
                    user.id,

                action=
                    "Status Changed",

                old_value=
                    old_display_status,

                new_value=
                    new_display_status

            )


            db.session.add(
                history
            )


            create_audit_log(
                user,
                "Ticket Status Changed",
                (
                    f"Ticket '{ticket.ticket_number}' status "
                    f"changed from '{old_display_status}' to "
                    f"'{new_display_status}'."
                )
            )


            # First response timestamp
            if (
                effective_status in {
                    "In Progress",
                    "Closed"
                }
                and ticket.first_response_at is None
            ):

                ticket.first_response_at = datetime.now(
                    timezone.utc
                )


            # Resolution timestamp
            if effective_status == "Closed":

                ticket.resolved_at = datetime.now(
                    timezone.utc
                )

            elif (
                effective_status in {
                    "Open",
                    "In Progress"
                }
                and old_status == "Closed"
            ):

                # Reopening clears the previous resolution timestamp.
                ticket.resolved_at = None


    # -----------------------------------------------------
    # CATEGORY
    # -----------------------------------------------------

    if "category" in data:

        if not has_permission(
            user,
            "tickets.update"
        ):

            return jsonify({
                "success": False,
                "message": "You do not have permission to update tickets."
            }), 403


        new_category = normalize_category(
            data.get(
                "category",
                ""
            )
        )


        if not new_category:

            return jsonify({
                "success": False,
                "message": "Invalid ticket category."
            }), 400


        old_category = ticket.category


        if old_category != new_category:

            ticket.category = new_category


            db.session.add(
                TicketHistory(
                    ticket_id=
                        ticket.id,

                    user_id=
                        user.id,

                    action=
                        "Category Changed",

                    old_value=
                        old_category,

                    new_value=
                        new_category

                )
            )


            create_audit_log(
                user,
                "Ticket Category Changed",
                (
                    f"Ticket '{ticket.ticket_number}' category "
                    f"changed from '{old_category}' to '{new_category}'."
                )
            )


    # -----------------------------------------------------
    # PRIORITY
    # -----------------------------------------------------

    if "priority" in data:

        if not has_permission(
            user,
            "tickets.update"
        ):

            return jsonify({
                "success": False,
                "message": "You do not have permission to update tickets."
            }), 403


        new_priority = str(
            data.get(
                "priority",
                ""
            )
        ).strip().capitalize()


        allowed_priorities = {
            "Low",
            "Medium",
            "High",
            "Critical"
        }


        if new_priority not in allowed_priorities:

            return jsonify({
                "success": False,
                "message": "Invalid priority."
            }), 400


        old_priority = ticket.priority


        if old_priority != new_priority:

            ticket.priority = new_priority


            history = TicketHistory(

                ticket_id=
                    ticket.id,

                user_id=
                    user.id,

                action=
                    "Priority Changed",

                old_value=
                    old_priority,

                new_value=
                    new_priority

            )


            db.session.add(
                history
            )


            create_audit_log(
                user,
                "Ticket Priority Changed",
                _priority_change_audit_details(
                    ticket,
                    old_priority,
                    new_priority,
                    user
                )
            )


        elif data.get("confirm_priority") is True:

            # Recording confirmation lets the AI measure correct predictions,
            # not only overrides.
            priority_events = sorted(
                (
                    item for item in ticket.history
                    if item.action in {
                        "Priority Changed",
                        "Priority Confirmed"
                    }
                ),
                key=lambda item: (
                    item.created_at,
                    item.id
                )
            )

            already_confirmed = (
                bool(priority_events)
                and priority_events[-1].action == "Priority Confirmed"
                and priority_events[-1].new_value == new_priority
            )

            if not already_confirmed:

                db.session.add(
                    TicketHistory(
                        ticket_id=
                            ticket.id,
                        user_id=
                            user.id,
                        action=
                            "Priority Confirmed",
                        old_value=
                            old_priority,
                        new_value=
                            new_priority
                    )
                )

                create_audit_log(
                    user,
                    "Ticket Priority Confirmed",
                    _priority_confirm_audit_details(
                        ticket,
                        new_priority
                    )
                )


    # -----------------------------------------------------
    # ASSIGNMENT
    # -----------------------------------------------------

    if "assigned_agent_id" in data:

        if not has_permission(
            user,
            "tickets.assign"
        ):

            return jsonify({
                "success": False,
                "message": "You do not have permission to assign tickets."
            }), 403


        new_agent_id = data.get(
            "assigned_agent_id"
        )


        # Allow unassigning
        if (
            new_agent_id is None
            or new_agent_id == ""
        ):

            new_agent = None

        else:

            try:

                new_agent_id = int(
                    new_agent_id
                )

            except (
                ValueError,
                TypeError
            ):

                return jsonify({
                    "success": False,
                    "message": "Invalid assigned agent ID."
                }), 400


            new_agent = db.session.scalar(
                select(User).where(
                    User.id ==
                    new_agent_id
                )
            )


            if new_agent is None:

                return jsonify({
                    "success": False,
                    "message": "Assigned agent not found."
                }), 404


            if (
                new_agent.role is None
                or new_agent.role.name not in {
                    "IT Support",
                    "Administrator"
                }
            ):

                return jsonify({
                    "success": False,
                    "message": "Tickets can only be assigned to IT Support staff or Administrators."
                }), 400


            if not new_agent.is_active:

                return jsonify({
                    "success": False,
                    "message": "Tickets can only be assigned to active IT Support staff or Administrators."
                }), 400


        old_agent = ticket.assigned_agent


        old_agent_name = (
            old_agent.username
            if old_agent
            else "Not Assigned"
        )


        new_agent_name = (
            new_agent.username
            if new_agent
            else "Not Assigned"
        )


        if (
            ticket.assigned_agent_id !=
            (
                new_agent.id
                if new_agent
                else None
            )
        ):

            ticket.assigned_agent_id = (
                new_agent.id
                if new_agent
                else None
            )


            history = TicketHistory(

                ticket_id=
                    ticket.id,

                user_id=
                    user.id,

                action=
                    "Assignment Changed",

                old_value=
                    old_agent_name,

                new_value=
                    new_agent_name

            )


            db.session.add(
                history
            )


            create_audit_log(
                user,
                "Ticket Assignment Changed",
                (
                    f"Ticket '{ticket.ticket_number}' assignment "
                    f"changed from '{old_agent_name}' to '{new_agent_name}'."
                )
            )


    # -----------------------------------------------------
    # OPTIONAL COMMENT (unified update)
    # -----------------------------------------------------
    # Lets the UI save field changes and post a comment in one
    # request. Everything below is committed together, so a
    # failure never leaves the ticket half-updated.

    if "comment" in data:

        comment_text = str(
            data.get(
                "comment"
            ) or ""
        ).strip()


        if comment_text:

            if not has_permission(
                user,
                "comments.create"
            ):

                return jsonify({
                    "success": False,
                    "message": "You do not have permission to add comments."
                }), 403


            if len(comment_text) > MAX_COMMENT_LENGTH:

                return jsonify({
                    "success": False,
                    "message": "Comment is too long. Maximum is 1000 characters."
                }), 400


            db.session.add(
                Comment(
                    ticket_id=
                        ticket.id,

                    user_id=
                        user.id,

                    message=
                        comment_text
                )
            )


            db.session.add(
                TicketHistory(
                    ticket_id=
                        ticket.id,

                    user_id=
                        user.id,

                    action=
                        "Comment Added"
                )
            )


            create_audit_log(
                user,
                "Comment Added",
                (
                    f"Comment added to ticket '{ticket.ticket_number}'."
                )
            )


    # -----------------------------------------------------
    # UPDATE TIMESTAMP
    # -----------------------------------------------------

    ticket.updated_at = datetime.now(
        timezone.utc
    )


    # -----------------------------------------------------
    # SAVE
    # -----------------------------------------------------

    db.session.commit()


    return jsonify({

        "success":
            True,

        "message":
            "Ticket updated successfully.",

        "ticket":
            serialize_ticket(ticket, user)

    }), 200

    
# =========================================================
# ADD COMMENT
# =========================================================

@tickets_bp.route(
    "/<ticket_number>/comments",
    methods=["POST"]
)
def add_comment(
    ticket_number
):

    # Validate ticket number format
    if not validate_ticket_number(
        ticket_number
    ):

        return jsonify({
            "success": False,
            "message": "Invalid ticket number."
        }), 400


    user = get_current_user()


    if user is None:

        return jsonify({
            "success": False,
            "message": "Authentication required."
        }), 401


    if not has_permission(
        user,
        "comments.create"
    ):

        return jsonify({
            "success": False,
            "message": "You do not have permission to add comments."
        }), 403


    ticket = db.session.scalar(
        select(Ticket).where(
            Ticket.ticket_number ==
            ticket_number
        )
    )


    if ticket is None:

        return jsonify({
            "success": False,
            "message": "Ticket not found."
        }), 404


    if not can_access_ticket(
        user,
        ticket
    ):

        return jsonify({
            "success": False,
            "message": "You do not have access to this ticket."
        }), 403


    if ticket.status == "Closed":

        return jsonify({
            "success": False,
            "message": (
                "Closed tickets do not allow further communication. "
                "Please open a new ticket for further assistance."
            )
        }), 409


    data = request.get_json(
        silent=True
    )


    if not isinstance(
        data,
        dict
    ):

        return jsonify({
            "success": False,
            "message": "Invalid request."
        }), 400


    message = str(
        data.get(
            "message",
            ""
        )
    ).strip()


    if not message:

        return jsonify({
            "success": False,
            "message": "Comment cannot be empty."
        }), 400


    if len(message) > MAX_COMMENT_LENGTH:

        return jsonify({
            "success": False,
            "message": (
                "Comment is too long. Maximum is "
                f"{MAX_COMMENT_LENGTH} characters."
            )
        }), 400


    comment = Comment(

        ticket_id=
            ticket.id,

        user_id=
            user.id,

        message=
            message

    )


    db.session.add(
        comment
    )


    ticket.updated_at = datetime.now(
        timezone.utc
    )


    history = TicketHistory(

        ticket_id=
            ticket.id,

        user_id=
            user.id,

        action=
            "Comment Added"

    )


    db.session.add(
        history
    )


    create_audit_log(
        user,
        "Comment Added",
        (
            f"Comment added to ticket '{ticket.ticket_number}'."
        )
    )


    db.session.commit()


    return jsonify({

        "success":
            True,

        "message":
            "Comment added successfully."

    }), 201


# =========================================================
# VIEW / DOWNLOAD ATTACHMENT
# =========================================================

@tickets_bp.route(
    "/<ticket_number>/attachments/<int:attachment_id>",
    methods=["GET"]
)
def get_attachment(
    ticket_number,
    attachment_id
):

    # Validate ticket number format
    if not validate_ticket_number(
        ticket_number
    ):

        return jsonify({
            "success": False,
            "message": "Invalid ticket number."
        }), 400


    user = get_current_user()


    if user is None:

        return jsonify({
            "success": False,
            "message": "Authentication required."
        }), 401


    ticket = db.session.scalar(
        select(Ticket).where(
            Ticket.ticket_number ==
            ticket_number
        )
    )


    if ticket is None:

        return jsonify({
            "success": False,
            "message": "Ticket not found."
        }), 404


    if not can_access_ticket(
        user,
        ticket
    ):

        return jsonify({
            "success": False,
            "message": "You do not have access to this ticket."
        }), 403


    attachment = db.session.scalar(
        select(Attachment).where(
            Attachment.id ==
            attachment_id,

            Attachment.ticket_id ==
            ticket.id
        )
    )


    if attachment is None:

        return jsonify({
            "success": False,
            "message": "Attachment not found."
        }), 404


    if not attachment.file_data:

        return jsonify({
            "success": False,
            "message": "Attachment data is unavailable."
        }), 404


    download = (
        request.args.get(
            "download"
        ) == "1"
    )


    inline_types = {
        "image/png",
        "image/jpeg",
        "application/pdf",
        "text/plain"
    }


    as_attachment = (
        download
        or attachment.mime_type not in inline_types
    )


    return send_file(

        BytesIO(
            attachment.file_data
        ),

        mimetype=
            attachment.mime_type,

        as_attachment=
            as_attachment,

        download_name=
            secure_filename(
                attachment.original_filename
            ),

        max_age=
            0

    )