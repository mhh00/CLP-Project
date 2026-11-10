# Secure AI-Assisted IT Helpdesk Management System

A university cybersecurity project: an IT helpdesk web application with role-based access, an AI-assisted severity assessment for tickets, and a hardened Docker deployment behind Nginx.

## Status

- The remediation changes for the findings in [docs/SECURITY-REMEDIATION-LOG.md](docs/SECURITY-REMEDIATION-LOG.md) are merged. Open items and decisions are recorded there.
- The production image is the Alpine-based candidate merged in PR #13.
- The deployment is documented for a **controlled LAN trial**. It serves plain HTTP. Do not use it for sensitive employee data without an approved risk acceptance. See [docs/PRODUCTION-DEPLOYMENT.md](docs/PRODUCTION-DEPLOYMENT.md).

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
| docs/ | Security, deployment and scanning documentation |
| .github/workflows/ | Security scanning and runtime validation in CI |
| Dockerfile, compose.yaml | Container image and the Compose stack |

## Running the application with Docker

Prerequisites: Docker with the Compose plugin.

1. Set a strong SECRET_KEY in an untracked .env file in the project root. Do not use the CI key. See [deploy/production.env.example](deploy/production.env.example).
2. Start the stack:

   ~~~bash
   docker compose up --build -d
   ~~~

3. Open http://127.0.0.1:8080.
4. Stop the stack with docker compose down. Add -v only if you intend to delete the database volume.

A new database is created with an administrator account admin / admin. **Change this password before anyone else uses the system.**

For step-by-step deployment on an Ubuntu VM, including Docker installation, LAN access, firewall considerations, test accounts, and permission troubleshooting, see the [Ubuntu Linux deployment guide](docs/LINUX-DEPLOYMENT.md).

## Testing

- **Automated checks:** the Security Scanning workflow runs on pull requests to main, on pushes to main, weekly, and on demand. It covers Bandit, pip-audit, Trivy, the OWASP ZAP baseline, the application security and CSRF tests, importer tests, Nginx hardening tests and the runtime validation. See [docs/SECURITY-SCANNING.md](docs/SECURITY-SCANNING.md).
- **Smoke test against a running stack:**

  ~~~bash
  python backend/test_security_controls.py --base-url http://127.0.0.1:8080
  ~~~

- **Local-only Nginx hardening tests** send deliberate bursts of traffic. Run them only against a local stack, never a public one.

## Security documentation

- [docs/SECURITY-REMEDIATION-LOG.md](docs/SECURITY-REMEDIATION-LOG.md): findings, changes, evidence and decisions
- [docs/CSRF-CSP-SECURITY-HEADERS.md](docs/CSRF-CSP-SECURITY-HEADERS.md): CSRF protection and browser security headers
- [docs/DOS-DDOS-PROTECTION.md](docs/DOS-DDOS-PROTECTION.md): rate limiting, lockouts and client IP handling
- [docs/PRODUCTION-DEPLOYMENT.md](docs/PRODUCTION-DEPLOYMENT.md): LAN deployment and the operational checklist
- [docs/LINUX-DEPLOYMENT.md](docs/LINUX-DEPLOYMENT.md): Ubuntu Linux deployment guide (HTTP-only)
- [docs/SECURITY-SCANNING.md](docs/SECURITY-SCANNING.md): scanners, schedule and limitations

## Known limitations

- Plain HTTP only; TLS is not configured.
- Rate-limit and lockout thresholds were tested locally only and should be reviewed against real traffic before production.
- Client IP attribution must be configured correctly behind Nginx before the rate limits and audit logs can be relied on.
- The AI severity classifier is an assistive tool. Tickets flagged needsReview must be confirmed by a person.
