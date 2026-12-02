# Testing guide

This document separates local unit tests, AI evaluation, tests against a running Docker stack and GitHub Actions checks. Run commands from the repository root unless a section says to change directory.

## 1. Prepare a local Python environment

Use Python 3.12 for consistency with the Docker image and GitHub Actions workflow.

### Ubuntu/Linux

~~~bash
cd backend
python3.12 -m venv venv
source venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
~~~

### Windows PowerShell

~~~powershell
Set-Location backend
py -3.12 -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
~~~

The virtual environment is stored under backend/venv, which is excluded from Git. Keep the environment active while running Python tests.

## 2. Run the backend unit tests

From the backend directory, with the virtual environment active:

~~~bash
python -m unittest discover -s . -p "test_*.py" -v
~~~

This discovers Python unittest modules under backend, including the file-signature, local HTTP test-client, time utility and AI pipeline/importer tests.

You can also run the AI tests separately:

~~~bash
python -m unittest ai.test_severity_pipeline ai.test_import_labeled -v
~~~

The severity pipeline test loads the model. If a local model file is missing, the application can prepare it by running the fast training process. The AI model files are generated locally and are not committed to Git.

The JavaScript AI panel logic test is separate from Python unittest discovery. From backend:

~~~bash
node ai/test_ai_panel.js
~~~

The real-page browser test uses a simulated browser and requires Node.js and npm:

~~~bash
python ai/ui_browser_test.py
~~~

The AI end-to-end smoke test starts the real application against a throw-away database:

~~~bash
python ai/e2e_smoke_test.py
~~~

For the AI model's release gates, run:

~~~bash
python ai/evaluate_severity.py
python ai/progress_check.py --run-gates
~~~

See [AI-MODEL-LIFECYCLE.md](AI-MODEL-LIFECYCLE.md) for what the evaluation checks and how to interpret its results.

## 3. Test the running Docker deployment

Start the Compose stack from the repository root:

~~~bash
docker compose up --build -d
docker compose ps -a
~~~

Wait until the app reports healthy and Nginx is running. Run the application security smoke test from the repository root:

~~~bash
python backend/test_security_controls.py --base-url http://127.0.0.1:8080
~~~

This test checks the application response, browser security headers, CSRF enforcement and session-cookie attributes through Nginx.

If you changed the host port, use the new port in --base-url. If you use .env.production, use the corresponding Compose --env-file option in Docker commands.

## 4. Local-only Nginx hardening tests

The Nginx integration test deliberately sends request bursts, an oversized request, slow connections and a concurrent-connection check. Run it only against a local test stack:

~~~bash
python backend/test_nginx_hardening.py --base-url http://127.0.0.1:8080
~~~

The script rejects non-loopback targets. Do not point it at a public service, shared production system or another organisation's server. These tests can temporarily consume connections and cause rate-limit responses.

## 5. Login rate-limit test: caution

The login rate-limit test deliberately sends incorrect passwords and can lock the account used for testing. Create a dedicated temporary Employee account first. **Never use the real Administrator account.**

Run from the backend directory:

~~~bash
python test_login_rate_limit.py --base-url http://127.0.0.1:8080
~~~

The test intentionally triggers the first account lockout, which lasts 15 minutes under the current test policy. Wait for the lockout to expire and verify the test account can sign in again. Do not run it against a shared or live service.

## 6. GitHub Actions: when does CI run?

The current .github/workflows/security-scanning.yml workflow is configured with workflow_dispatch only.

**It does not run automatically on pushes, pull requests or a weekly schedule.** A contributor must start it manually:

1. Open the repository on GitHub.
2. Select the **Actions** tab.
3. Select **Security Scanning**.
4. Select **Run workflow**.
5. Choose the branch to scan and start the workflow.

The workflow currently runs these groups of checks:

| Job / check | What it covers |
|---|---|
| Python security | Bandit source scan, pip-audit dependency report and the local HTTP helper regression test |
| Container security | Trivy filesystem/configuration/secret-pattern scan, Docker image vulnerability scan and selected runtime applicability evidence |
| OWASP ZAP baseline | Starts the Compose stack and runs a passive baseline scan against the local HTTP service |
| Application smoke checks | Security headers, CSRF behavior and session-cookie attributes |
| Time and importer regression checks | UTC/Bahrain time utility tests and labelled-ticket importer tests |
| Nginx hardening regression | Local-only Nginx rate-limit, request-size, timeout and connection checks |
| Runtime validation | Candidate image model integrity and prediction, non-root UID/GID, writable instance volume and no published Flask host port |

The workflow uploads scan and runtime reports as GitHub Actions artifacts. The exact scans and limitations are described in [SECURITY-SCANNING.md](SECURITY-SCANNING.md).

A successful workflow does **not** mean the application has no vulnerabilities. Several scanner steps are report-first and do not fail solely because a finding is reported; ZAP is passive and is not an authenticated penetration test. Review the reports and residual risks.

The workflow also does not currently run the entire local unittest discovery command in Section 2. Run the local tests separately when changing backend or AI logic.

## 7. Suggested checks before a handover or release

Before calling a build ready for handover:

1. Run the backend unittest suite from Section 2.
2. Run the AI evaluation gates and keep the actual output.
3. Build and start the Compose stack on the intended target operating system.
4. Run the application security smoke test.
5. Run the local-only Nginx tests against a disposable local stack.
6. Complete a manual workflow check for Employee, IT Support and Administrator roles.
7. Check database persistence, AI feedback export, secret-key persistence and backup/restore on a test deployment.
8. Manually trigger GitHub Actions and review its reports.
9. Record the exact Git commit, Python/scikit-learn versions, image base, test results and known limitations.

Do not describe a test as passed unless it was actually run and its result was checked.
