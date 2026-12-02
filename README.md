# Secure AI-Assisted IT Helpdesk Management System

A university cybersecurity project: an IT helpdesk web application with role-based access, an AI-assisted severity assessment for tickets, and a hardened Docker deployment behind Nginx.

## Status and deployment scope

- The Dockerfile currently builds the Alpine-based experimental candidate. GitHub Actions includes image and runtime checks, but passing automated checks does not certify the image as vulnerability-free or suitable for unrestricted production use.
- The documented deployment is for a **controlled LAN trial**. It serves plain HTTP, so browser traffic is not encrypted. Do not use it for sensitive employee data unless the organisation has explicitly accepted the risk and approved the deployment. See [docs/PRODUCTION-DEPLOYMENT.md](docs/PRODUCTION-DEPLOYMENT.md).
- The Windows Docker Desktop guide explains a known client-IP attribution limitation that can affect IP-based rate limiting, lockouts and audit records.

## Technology

- Backend: Flask, SQLAlchemy, Flask-Limiter, Gunicorn
- Database: SQLite (stored in a named Docker volume)
- Frontend: HTML, CSS and JavaScript
- AI: scikit-learn severity model, trained during the image build
- Infrastructure: Docker Compose, Nginx and Redis

## Repository layout

| Path | Contents |
|---|---|
| backend/ | Flask application, routes, authentication, AI code and tests |
| frontend/ | Static pages, scripts and styles |
| deploy/ | Nginx configuration and the production environment template |
| docs/ | Security, deployment, backup and recovery documentation |
| .github/workflows/ | Security scanning and runtime validation in CI |
| Dockerfile, compose.yaml | Container image and the Compose stack |

## Quick start with Docker

Prerequisites: Git, Docker Engine or Docker Desktop, and Docker Compose v2.

Clone the repository and enter the project directory:

~~~bash
git clone https://github.com/mhh00/CLP-Project.git
cd CLP-Project
git switch main
~~~

Build and start the application:

~~~bash
docker compose up --build -d
~~~

Open the application on the Docker host:

http://localhost:8080

The default host port is 8080. To use a different host port, edit the Nginx `ports` mapping in `compose.yaml` (for example, `8090:80`), then run `docker compose up -d nginx`. Keep the container port at 80. See the **Change the host port** section in the [Ubuntu guide](docs/LINUX-DEPLOYMENT.md) or [Windows guide](docs/PRODUCTION-DEPLOYMENT.md) for firewall and test-URL instructions.

### What happens on the first startup

The command above builds the application image and starts the Compose services. On a fresh deployment:

1. Compose creates the persistent application-data volume and prepares its permissions.
2. If no SECRET_KEY value is supplied through the environment, the Flask application generates a random secret key and stores it in the persistent instance directory. The key is reused on later restarts.
3. The database initialization process creates the SQLite database and the required tables and roles if they do not already exist.
4. If the database contains no users, the initialization process creates the default Administrator account:
   - Username: **admin**
   - Password: **admin**
5. The generated AI feedback directory is created and its permissions are prepared for the application.
6. The application starts behind Nginx. The severity model is trained during the Docker image build.

**Change the default admin password immediately after the first login.** The default account is only created when the database has no users. Existing accounts, database records and a previously generated secret key are preserved; restarting the stack does not reset them.

No environment file is required for the basic quick start because the application can generate and persist its own secret key. An explicit SECRET_KEY may be supplied through a protected .env file when required. See [deploy/production.env.example](deploy/production.env.example) and the deployment guides. Never commit environment files or secret keys.

### Start, stop and preserve data

~~~bash
# Show service status and health
docker compose ps -a

# Follow application logs
docker compose logs -f app

# Stop containers and the Compose network while keeping application data
docker compose down
~~~

**Do not run docker compose down -v unless you intentionally want to delete the database volume.** Removing the volume deletes the SQLite database and the generated secret key stored there. AI feedback is stored separately in backend/ai/data/generated.

For complete fresh-machine setup, LAN access, firewall configuration and troubleshooting, see the [Ubuntu Linux deployment guide](docs/LINUX-DEPLOYMENT.md) or the [Windows/Docker Desktop deployment guide](docs/PRODUCTION-DEPLOYMENT.md).

## Backups, updates and recovery

The application has two persistent data locations: the helpdesk_instance Docker volume (database and automatically generated secret key) and the host directory backend/ai/data/generated (AI feedback and generated training exports). Back up both, plus the environment file used by the deployment, if one exists.

Follow [docs/BACKUP-RESTORE.md](docs/BACKUP-RESTORE.md) for step-by-step backup, restore, safe update and rollback instructions. Take a backup before updating the application or moving it to another machine.

## Testing

- **Automated checks:** the Security Scanning workflow is manually triggered from the GitHub Actions **Actions** tab. It covers Bandit, pip-audit, Trivy, the OWASP ZAP baseline, application security and CSRF tests, importer tests, Nginx hardening tests and runtime validation. See [docs/SECURITY-SCANNING.md](docs/SECURITY-SCANNING.md).
- **Smoke test against a running stack:**

  ~~~bash
  python backend/test_security_controls.py --base-url http://127.0.0.1:8080
  ~~~

- **Local-only Nginx hardening tests** send deliberate bursts of traffic. Run them only against a local stack, never a public one.

## Security documentation

- [docs/SECURITY-REMEDIATION-LOG.md](docs/SECURITY-REMEDIATION-LOG.md): findings, changes, evidence and decisions
- [docs/CSRF-CSP-SECURITY-HEADERS.md](docs/CSRF-CSP-SECURITY-HEADERS.md): CSRF protection and browser security headers
- [docs/DOS-DDOS-PROTECTION.md](docs/DOS-DDOS-PROTECTION.md): rate limiting, lockouts and client IP handling
- [docs/PRODUCTION-DEPLOYMENT.md](docs/PRODUCTION-DEPLOYMENT.md): Windows/Docker Desktop LAN deployment and IP attribution notes
- [docs/LINUX-DEPLOYMENT.md](docs/LINUX-DEPLOYMENT.md): complete Ubuntu Linux deployment guide (HTTP-only)
- [docs/BACKUP-RESTORE.md](docs/BACKUP-RESTORE.md): backups, restoration, safe updates and rollback
- [docs/SECURITY-SCANNING.md](docs/SECURITY-SCANNING.md): scanners, schedule and limitations

## Known limitations

- Plain HTTP only; TLS is not configured.
- Rate-limit and lockout thresholds should be reviewed against real traffic before any wider deployment.
- Client IP attribution depends on the network path in front of Nginx. Windows Docker Desktop and additional reverse proxies can expose a gateway/proxy address instead of the original client address. Do not rely on per-client IP controls until this has been tested in the target environment.
- The AI severity classifier is an assistive tool. Tickets flagged needsReview must be confirmed by a person.
