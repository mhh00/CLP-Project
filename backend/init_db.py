from app import app
from extensions import   db
from models import Role, Permission, AuditLogArchive


ROLES = {
    "Employee": "Standard employee who submits and tracks support tickets.",
    "IT Support": "IT support staff who manage and resolve support tickets.",
    "Administrator": "IT support staff with full system administration access."
}


PERMISSIONS = {
    "tickets.create": "Create support tickets.",
    "tickets.view_own": "View tickets created by the current user.",
    "tickets.view_assigned": "View tickets assigned to the current agent.",
    "tickets.view_all": "View all support tickets.",
    "tickets.update": "Update ticket information and status.",
    "tickets.assign": "Assign tickets to IT support staff, including administrators.",
    "comments.create": "Add comments to support tickets.",
    "attachments.upload": "Upload files to support tickets.",
    "users.manage": "Create, update, and disable user accounts.",
    "roles.manage": "Manage roles and permissions.",
    "audit.view": "View system audit logs.",
    "ai.view": "View AI severity predictions."
}


with app.app_context():

    db.create_all()

    AuditLogArchive.__table__.create(
        bind=db.engine,
        checkfirst=True
    )


    # -----------------------------------------------------
    # CREATE ROLES
    # -----------------------------------------------------

    roles = {}

    for name, description in ROLES.items():

        role = db.session.execute(
            db.select(Role).where(
                Role.name == name
            )
        ).scalar_one_or_none()


        if role is None:

            role = Role(
                name=name,
                description=description
            )

            db.session.add(role)


        roles[name] = role


    db.session.flush()


    # -----------------------------------------------------
    # CREATE PERMISSIONS
    # -----------------------------------------------------

    permissions = {}

    for name, description in PERMISSIONS.items():

        permission = db.session.execute(
            db.select(Permission).where(
                Permission.name == name
            )
        ).scalar_one_or_none()


        if permission is None:

            permission = Permission(
                name=name,
                description=description
            )

            db.session.add(permission)


        permissions[name] = permission


    db.session.flush()


    # -----------------------------------------------------
    # EMPLOYEE PERMISSIONS
    # -----------------------------------------------------

    roles["Employee"].permissions = [
        permissions["tickets.create"],
        permissions["tickets.view_own"],
        permissions["comments.create"],
        permissions["attachments.upload"]
    ]


    # -----------------------------------------------------
    # IT SUPPORT PERMISSIONS
    # -----------------------------------------------------

    roles["IT Support"].permissions = [
        permissions["tickets.view_assigned"],
        permissions["tickets.view_all"],
        permissions["tickets.update"],
        permissions["tickets.assign"],
        permissions["comments.create"],
        permissions["attachments.upload"],
        permissions["ai.view"]
    ]


    # -----------------------------------------------------
    # ADMINISTRATOR PERMISSIONS
    # -----------------------------------------------------

    roles["Administrator"].permissions = list(
        permissions.values()
    )


    db.session.commit()


    print("Database initialized successfully.")
    print("Roles and permissions created successfully.")