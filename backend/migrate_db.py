from app import app
from extensions import db

from sqlalchemy import text


with app.app_context():

    inspector = db.inspect(
        db.engine
    )

    columns = inspector.get_columns(
        "attachments"
    )


    column_names = {
        column["name"]
        for column in columns
    }


    if "file_data" not in column_names:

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