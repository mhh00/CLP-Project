from getpass import getpass

from werkzeug.security import generate_password_hash

from app import app
from extensions import db
from models import User, Role


USERS = [
    {
        "username": "employee",
        "email": "employee@company.com",
        "role": "Employee"
    },
    {
        "username": "it_support",
        "email": "it.support@company.com",
        "role": "IT Support"
    },
    {
        "username": "admin",
        "email": "admin@company.com",
        "role": "Administrator"
    }
]


with app.app_context():

    print()
    print("========================================")
    print("SECURE IT HELPDESK - CREATE USERS")
    print("========================================")
    print()


    for user_data in USERS:

        username = user_data["username"]
        email = user_data["email"]
        role_name = user_data["role"]


        # -------------------------------------------------
        # CHECK ROLE
        # -------------------------------------------------

        role = db.session.execute(
            db.select(Role).where(
                Role.name == role_name
            )
        ).scalar_one_or_none()


        if role is None:

            print(
                f"[ERROR] Role '{role_name}' does not exist."
            )

            print(
                "Run 'python init_db.py' first."
            )

            raise SystemExit(1)


        # -------------------------------------------------
        # CHECK EXISTING USER
        # -------------------------------------------------

        existing_user = db.session.execute(
            db.select(User).where(
                User.username == username
            )
        ).scalar_one_or_none()


        if existing_user is not None:

            print(
                f"[SKIP] User '{username}' already exists."
            )

            continue


        # -------------------------------------------------
        # GET PASSWORD
        # -------------------------------------------------

        print(
            f"Creating user: {username}"
        )

        print(
            f"Role: {role_name}"
        )


        password = getpass(
            "Enter password: "
        )


        confirm_password = getpass(
            "Confirm password: "
        )


        if not password:

            print(
                "[ERROR] Password cannot be empty."
            )

            raise SystemExit(1)


        if password != confirm_password:

            print(
                "[ERROR] Passwords do not match."
            )

            raise SystemExit(1)


        # -------------------------------------------------
        # HASH PASSWORD
        # -------------------------------------------------

        password_hash = generate_password_hash(
            password
        )


        # -------------------------------------------------
        # CREATE USER
        # -------------------------------------------------

        user = User(
            username=username,
            email=email,
            password_hash=password_hash,
            role_id=role.id
        )


        db.session.add(user)


        print(
            f"[OK] {username} prepared."
        )

        print()


    db.session.commit()


    print()
    print("========================================")
    print("USER CREATION COMPLETE")
    print("========================================")
    print()