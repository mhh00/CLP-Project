# System architecture

This document describes the current Docker Compose deployment and the main request/data paths. It is intended for maintainers and people preparing a deployment handover.

## 1. Runtime architecture

~~~mermaid
flowchart LR
    B[Employee / IT Support / Administrator browser]
    subgraph HOST[Docker host: Ubuntu or Windows Docker Desktop]
        PORT[Host TCP port 8080]
        subgraph NET[Private Docker Compose network]
            N[Nginx reverse proxy :80]
            G[Gunicorn :5000]
            F[Flask application]
            R[(Redis)]
            DB[(SQLite database)]
            AI[AI severity module]
            M[TF-IDF + Logistic Regression model]
            RULES[Severity and safety rules]
        end
        VOL[(helpdesk_instance volume)]
        FEED[(backend/ai/data/generated)]
    end

    B -->|HTTP| PORT
    PORT --> N
    N -->|proxy request| G
    G --> F
    F -->|SQLAlchemy ORM| DB
    DB --- VOL
    F -->|rate-limit counters| R
    F -->|ticket title + description| AI
    AI --> M
    AI --> RULES
    AI -->|prediction + confidence| F
    F -->|prediction and ticket history| DB
    F -->|exported staff decisions| FEED
~~~

### Request path

1. A user opens the helpdesk from a browser. The current Compose file publishes host TCP port 8080 and forwards it to Nginx's container port 80.
2. Nginx is the only service that publishes a host port. It applies request limits, upload-size limits, security headers and reverse-proxy settings.
3. Nginx forwards the request across the private Compose network to Gunicorn on the app container's port 5000.
4. Gunicorn runs the Flask application using two workers and four threads per worker by default in Compose.
5. Flask handles authentication, authorization, ticket operations and administrator functions. SQLAlchemy reads and writes application records in SQLite.
6. Flask-Limiter uses Redis for shared rate-limit counters. Redis is not the helpdesk database and does not store tickets or user accounts.
7. Ticket severity assessment is performed by the AI module inside the Flask application. The AI uses the ticket title and description, a trained model and severity/risk rules. The resulting prediction and related metadata are recorded by the application.

## 2. Main services

| Service | Responsibility | Network/storage |
|---|---|---|
| Nginx | Public-facing reverse proxy, request limits, upload limits and browser security headers | Publishes host TCP 8080 to container TCP 80 |
| app | Gunicorn and Flask routes, authentication, permissions, tickets, AI integration and audit actions | Private container TCP 5000; runs as UID/GID 10001 |
| Redis | Shared Flask-Limiter rate-limit counters | Private container TCP 6379; not published to host |
| volume-init | Prepares ownership and permissions for persistent application data | One-shot service using the helpdesk_instance volume |
| generated-data-init | Prepares the AI feedback export directory for the non-root app user | One-shot service using the host generated-data directory |

The app and Redis ports are not published to the host. Do not expose them directly or bypass Nginx when accessing the application.

## 3. Persistent data

| Data | Location | Persistence |
|---|---|---|
| SQLite database, including users, tickets, comments, attachments, ticket history, AI predictions and audit records | /app/backend/instance/helpdesk.db inside the app container | Named Docker volume helpdesk_instance |
| Automatically generated Flask secret key, when no SECRET_KEY environment value is supplied | /app/backend/instance/secret_key | Same named volume |
| Explicit deployment SECRET_KEY, if configured | .env or .env.production on the host | Host environment file; back it up securely |
| Staff-labelled ticket export for later AI training | backend/ai/data/generated/ticket_training_export.jsonl on the host | Bind-mounted host directory |

The trained model and its SHA-256 file are stored in the application image under backend/ai/models. The Docker build creates them. They are not the same as the live feedback export. Backups must include the named volume, the generated AI feedback directory and the environment file used by the deployment. See [BACKUP-RESTORE.md](BACKUP-RESTORE.md).

## 4. AI request path and feedback path

During ticket creation, Flask sends the title and description to the AI severity module. The model uses TF-IDF word and character features with Logistic Regression. Rule-based checks apply severity floors for defined security incidents, service impacts and physical safety hazards. The response includes the suggested severity, model confidence, review information and model/rubric versions. AI is advisory; staff remain responsible for confirming and changing ticket priority.

Staff decisions are saved as ticket history and audit events. They do not automatically retrain the model. A maintainer can export eligible staff decisions to the generated JSONL file, review the report, explicitly include the feedback during retraining, and evaluate the new model before deploying it. See [AI-MODEL-LIFECYCLE.md](AI-MODEL-LIFECYCLE.md).

## 5. Startup sequence

The application image is built from the Dockerfile. During the image build it installs backend dependencies, copies backend/frontend files and runs the fast AI model training command.

When the Compose stack starts:

1. Redis starts and must pass its health check.
2. volume-init prepares the named application-data volume.
3. generated-data-init prepares backend/ai/data/generated on the host.
4. The app container starts as UID/GID 10001. Its image command runs database initialization and supported migrations once, then starts Gunicorn.
5. The app health check verifies that Gunicorn accepts connections on port 5000.
6. Nginx starts after the app reports healthy and accepts browser traffic on host port 8080.

A new database gets the default Administrator account admin / admin only if the database has no users. If no SECRET_KEY environment value is supplied, Flask creates a random key in the persistent instance directory. Change the default password immediately after the first login.

## 6. Trust boundaries and operational limitations

- **HTTP only:** The supplied stack does not configure TLS. Browser-to-server traffic is not encrypted. Keep the deployment limited to a controlled LAN trial until an approved encrypted deployment is configured and verified.
- **Proxy trust:** The app trusts one forwarded address in Compose. Nginx overwrites forwarding headers using the client address it observes. If Docker Desktop, NAT or an upstream proxy has already replaced the original client address, Flask cannot recover it. Validate IP attribution in the target environment before relying on per-IP lockouts, rate limits or audit addresses. See [PRODUCTION-DEPLOYMENT.md](PRODUCTION-DEPLOYMENT.md).
- **SQLite:** The database is a single-file SQLite database on a named Docker volume. Do not remove the volume as an ordinary update or troubleshooting step.
- **No automated email or SLA timers:** These functions are not part of the current prototype. Users must check the dashboard for status changes.
- **AI is decision support:** Predictions can be wrong, short or Arabic-language tickets can be low-information for the English-focused model, and safety/security concerns require human review.
