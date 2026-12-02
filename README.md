# Secure AI-Assisted IT Helpdesk Management System

A university cybersecurity project: an IT helpdesk web application with role-based access, an AI-assisted severity assessment for tickets, and a hardened Docker deployment behind Nginx.

## Status and deployment scope

- The main-branch Dockerfile uses the Alpine-based image selected in merged PR #13 after Trivy/ZAP remediation and runtime validation. The historical evidence and the Debian fallback procedure are documented in [docs/CONTAINER-IMAGE.md](docs/CONTAINER-IMAGE.md). Continue to scan and test each new build; no image scan certifies an image as vulnerability-free.
- The documented deployment is for a **controlled LAN trial**. It serves plain HTTP, so browser traffic is not encrypted. Do not use it for sensitive employee data unless the organisation has explicitly accepted the risk and approved the deployment. See [docs/PRODUCTION-DEPLOYMENT.md](docs/PRODUCTION-DEPLOYMENT.md).
- The Windows Docker Desktop guide explains a known client-IP attribution limitation that can affect IP-based rate limiting, lockouts and audit records.

## Technology

- Backend: Flask, SQLAlchemy, Flask-Limiter, Gunicorn
- Database: SQLite (stored in a named Docker volume)
- Frontend: HTML, CSS and JavaScript
- AI: scikit-learn severity model, trained during the image build
- Infrastructure: Docker Compose, Nginx and Redis

## Windows desktop application

A separate Windows desktop client is available for users who prefer to open the helpdesk in a desktop window. It is an Electron-based wrapper around the web application; it **does not include or run the Flask server, database, or AI model locally**. A running helpdesk server must already be available on the organisation's network.

- **Download:** [Secure IT Helpdesk Desktop 1.0.0](https://github.com/mhh00/CLP-Project/releases/tag/desktop-v1.0.0) (download `SecureITHelpdesk-Setup-x64.exe`) from the release assets.
- **Setup instructions:** [Desktop application README](https://github.com/mhh00/CLP-Project/blob/desktop-deployment/README.md), including server URL configuration, WebView2 requirements, offline setup and uninstall information.
- **Source and build workflow:** [desktop-deployment branch](https://github.com/mhh00/CLP-Project/tree/desktop-deployment).

During installation, enter the address of the existing helpdesk server, such as `http://192.168.1.50:8080`. The installer is currently unsigned, so Windows may display a security warning. The desktop client uses the same server and network security limitations described above; it does not add HTTPS encryption.

## Repository layout

| Path | Contents |
|---|---|
| backend/ | Flask application, routes, authentication, AI code and tests |
| frontend/ | Static pages, scripts and styles |
| deploy/ | Nginx configuration and the production environment template |
| docs/ | User, architecture, AI, configuration, testing, deployment, backup and security documentation |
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

## Configuration summary

The standard deployment can generate and persist its own Flask SECRET_KEY. The following table lists the main runtime settings; see [docs/CONFIGURATION.md](docs/CONFIGURATION.md) for defaults, safe-use notes and secret-key setup.

| Variable | Application default | Compose deployment |
|---|---|---|
| SECRET_KEY | Generated and saved in the instance volume when unset | Uses a supplied environment value or the saved generated key |
| RATELIMIT_STORAGE_URI | memory:// for local single-process development | redis://redis:6379/0 |
| TRUSTED_PROXY_COUNT | 0 | 1 (the included Nginx proxy) |
| SKIP_APP_DATABASE_INIT | 0 | 1 (the image command initializes/migrates before Gunicorn) |
| FLASK_DEBUG | 0 | 0 |
| FLASK_HOST | 0.0.0.0 for direct Flask execution only | Not used by Gunicorn in Docker |
| WEB_CONCURRENCY | 2 | 2 |
| GUNICORN_THREADS | 4 | 4 |

The browser-facing host port is configured in compose.yaml, not through an environment variable. The default is 8080:80. Do not expose the Flask 5000 or Redis 6379 ports directly.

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

The workflow is configured for manual dispatch only. It does **not** run automatically on pushes, pull requests or a weekly schedule. To run the backend unit tests locally, install backend/requirements.txt in a Python 3.12 virtual environment and run from backend:

~~~bash
python -m unittest discover -s . -p "test_*.py" -v
~~~

See [docs/TESTING.md](docs/TESTING.md) for the complete local test suite, AI evaluation, live-stack checks, and the exact GitHub Actions scope.

## Security documentation

- [docs/SECURITY-REMEDIATION-LOG.md](docs/SECURITY-REMEDIATION-LOG.md): findings, changes, evidence and decisions
- [docs/USER-GUIDE.md](docs/USER-GUIDE.md): Employee, IT Support and Administrator instructions from Appendix V
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): request flow, services, AI integration and persistent storage
- [docs/AI-MODEL-LIFECYCLE.md](docs/AI-MODEL-LIFECYCLE.md): training data, feedback export, retraining, evaluation and limitations
- [docs/CONFIGURATION.md](docs/CONFIGURATION.md): environment variables, secrets and internal ports
- [docs/TESTING.md](docs/TESTING.md): local unit tests, AI evaluation and GitHub Actions scope
- [docs/CONTAINER-IMAGE.md](docs/CONTAINER-IMAGE.md): Alpine image decision and Debian fallback
- [docs/HANDOVER.md](docs/HANDOVER.md): repository metadata, pre-handover validation and annotated release tag instructions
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
