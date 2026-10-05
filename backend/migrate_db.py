from app import app
from extensions import db

from sqlalchemy import text


CATEGORY_NORMALIZATION = {
    "hardware": "Hardware",
    "software": "Software",
    "network": "Network",
    "account": "Account & Access",
    "account & access": "Account & Access",
    "security": "Security",
    "other": "Other"
}


with app.app_context():

    inspector = db.inspect(
        db.engine
    )


    # =====================================================
    # ATTACHMENT COLUMNS
    # =====================================================

    attachment_columns = inspector.get_columns(
        "attachments"
    )

    attachment_column_names = {
        column["name"]
        for column in attachment_columns
    }


    if "file_data" not in attachment_column_names:

        with db.engine.begin() as connection:

            connection.execute(
                text(
                    "ALTER TABLE attachments "
                    "ADD COLUMN file_data BLOB"
                )
            )

        print(
            "[OK] Added file_data column to attachments."
        )

    else:

        print(
            "[OK] file_data column already exists."
        )


    # =====================================================
    # TICKET CATEGORY NORMALIZATION
    # =====================================================

    for stored_value, display_value in CATEGORY_NORMALIZATION.items():

        with db.engine.begin() as connection:

            connection.execute(
                text(
                    "UPDATE tickets "
                    "SET category = :display_value "
                    "WHERE LOWER(TRIM(category)) = :stored_value"
                ),
                {
                    "display_value": display_value,
                    "stored_value": stored_value
                }
            )


    # =====================================================
    # USER COLUMNS
    # =====================================================

    user_columns = inspector.get_columns(
        "users"
    )

    user_column_names = {
        column["name"]
        for column in user_columns
    }


    if "session_version" not in user_column_names:

        with db.engine.begin() as connection:

            connection.execute(
                text(
                    "ALTER TABLE users "
                    "ADD COLUMN session_version INTEGER "
                    "NOT NULL DEFAULT 0"
                )
            )

        print(
            "[OK] Added session_version column to users."
        )

    else:

        print(
            "[OK] session_version column already exists."
        )


    if "is_active" not in user_column_names:

        with db.engine.begin() as connection:

            connection.execute(
                text(
                    "ALTER TABLE users "
                    "ADD COLUMN is_active BOOLEAN "
                    "NOT NULL DEFAULT 1"
                )
            )

        print(
            "[OK] Added is_active column to users."
        )

    else:

        print(
            "[OK] is_active column already exists."
        )


    if "office_number" not in user_column_names:

        with db.engine.begin() as connection:

            connection.execute(
                text(
                    "ALTER TABLE users "
                    "ADD COLUMN office_number VARCHAR(30)"
                )
            )

        print(
            "[OK] Added office_number column to users."
        )

    else:

        print(
            "[OK] office_number column already exists."
        )


    if "office_name" not in user_column_names:

        with db.engine.begin() as connection:

            connection.execute(
                text(
                    "ALTER TABLE users "
                    "ADD COLUMN office_name VARCHAR(100)"
                )
            )

        print(
            "[OK] Added office_name column to users."
        )

    else:

        print(
            "[OK] office_name column already exists."
        )


    if "office_location" not in user_column_names:

        with db.engine.begin() as connection:

            connection.execute(
                text(
                    "ALTER TABLE users "
                    "ADD COLUMN office_location VARCHAR(100)"
                )
            )

        print(
            "[OK] Added office_location column to users."
        )

    else:

        print(
            "[OK] office_location column already exists."
        )
