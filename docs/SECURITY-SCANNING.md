# Automated security scanning

The `Security Scanning` GitHub Actions workflow provides repeatable security checks for the Secure IT Helpdesk project.

## Scanners

| Tool | What it checks | Report |
|---|---|---|
| Bandit | Common security issues in Python source code | `bandit.json` |
| pip-audit | Known vulnerabilities in the Python packages listed in `backend/requirements.txt` | `pip-audit.json` |
| Trivy filesystem/config scan | Dependency vulnerabilities, supported configuration misconfigurations, and detectable secret patterns in repository files | `trivy-filesystem.json` |
| Trivy image scan | High and critical OS/library vulnerabilities in the built Docker image | `trivy-image.json` |
| OWASP ZAP Baseline | Passive checks of the running web application, including public pages and common web security indicators | ZAP HTML/JSON reports in the workflow artifact |

## When scans run

The workflow runs on:
- Pull requests targeting `main`
- Pushes to `main`
- A weekly schedule
- Manual execution from the GitHub Actions tab using **Run workflow**

Python and Trivy reports are uploaded as GitHub Actions artifacts for 30 days. Download them from the relevant workflow run. The ZAP action attaches its own report artifact.

## Remediation record

The live change log is maintained in [`docs/SECURITY-REMEDIATION-LOG.md`](SECURITY-REMEDIATION-LOG.md). It records each original finding, the code before and after, why it was flagged, the reason for the replacement, and retest status. Update it whenever scanner output leads to a code or configuration change.

## How to review results

1. Open the repository's **Actions** tab.
2. Select **Security Scanning** and open the latest workflow run.
3. Review each job's log, then download `python-security-reports` and `trivy-security-reports`.
4. Download and inspect the ZAP baseline report. Record each relevant finding, severity, evidence, remediation, and retest result.

The current workflow is deliberately **report-first**: the purpose is to establish a baseline and help review existing findings before making all scanner alerts merge-blocking. Bandit and Trivy are configured to emit reports without failing on findings; pip-audit preserves the command result as a warning; the ZAP baseline does not fail the action merely because it discovers alerts. A successful workflow therefore means the scanners ran, **not** that the application has no vulnerabilities. Revisit this policy after reviewing the initial reports and deciding how to handle false positives and accepted risks.

## Important scope and limitations

- ZAP uses the passive Baseline scan against `http://127.0.0.1:8080/` inside an ephemeral GitHub-hosted runner. It starts the Compose stack with a disposable CI-only `SECRET_KEY`; it does not use the deployment's database or credentials.
- The ZAP baseline run is not an authenticated test of Employee, IT Support, or Administrator sessions, and it is not a full penetration test. Use the existing authorization regression tests for role and ticket-access checks.
- Trivy scans the Docker image built from the current repository revision. It does not scan a separately hosted production environment.
- Dependency audit and vulnerability results depend on the advisories available to each tool at scan time. Investigate applicability and fixed versions before changing packages.
- These tools can produce false positives and miss issues. Review each relevant finding and document exclusions rather than blindly suppressing alerts.
- Never expose the CI-only key, real user data, credentials, or session tokens in logs or reports. Do not run active or destructive scans against a production system without explicit authorisation.

## Suggested evidence for the university report

For each tool, retain the workflow run date, tool and scanner versions, findings by severity, selected examples, remediation decisions, and the post-remediation scan result. Distinguish **scan completed**, **finding confirmed**, **finding fixed**, and **risk accepted**. Do not claim the system is vulnerability-free based only on a clean scan.
