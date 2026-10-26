# Automated security scanning

The `Security Scanning` GitHub Actions workflow provides repeatable security checks for the Secure IT Helpdesk project. It also runs `backend/test_local_http_test_client.py` and asserts that Bandit B310 does not return in the local login-lockout and Nginx-hardening test helpers.

## Scanners

| Tool | What it checks | Report |
|---|---|---|
| Bandit | Common security issues in Python source code | `bandit.json` |
| Local HTTP helper regression test | Ensures security test clients reject non-loopback/non-HTTP targets and still handle HTTP error statuses | CI test output; Bandit B310 guard |
| pip-audit | Known vulnerabilities in the Python packages listed in `backend/requirements.txt` | `pip-audit.json` |
| Trivy filesystem/config scan | Dependency vulnerabilities, supported configuration misconfigurations, and detectable secret patterns in repository files | `trivy-filesystem.json` |
| Trivy image scan | High and critical OS/library vulnerabilities in the built Docker image | `trivy-image.json` |
| Trivy runtime applicability check | Presence of the flagged mount/namespace/terminal commands, Perl `Archive::Tar` module, and `systemd-homed` executable in the built image | `trivy-runtime-applicability.txt` |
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

The workflow is deliberately **report-first** for scanner findings: Bandit and Trivy emit reports without failing only because a finding is present; pip-audit preserves its result as a warning; and ZAP does not fail just because it discovers alerts. Separate regression checks can fail the job: the specific Bandit B324 dataset-hash finding must stay resolved, the application security/CSRF smoke test must pass, importer tests must pass, and the local-only Nginx hardening tests must pass. A successful workflow therefore means these checks ran and passed, **not** that the application has no vulnerabilities. Record the actual results and residual risks in [`SECURITY-REMEDIATION-LOG.md`](SECURITY-REMEDIATION-LOG.md).

## Important scope and limitations

- ZAP uses the passive Baseline scan against `http://127.0.0.1:8080/` inside an ephemeral GitHub-hosted runner. It starts the Compose stack with a disposable CI-only `SECRET_KEY`; it does not use the deployment's database or credentials.
- The ZAP baseline run is not an authenticated test of Employee, IT Support, or Administrator sessions, and it is not a full penetration test. Use the existing authorization regression tests for role and ticket-access checks.
- Trivy scans the Docker image built from the current repository revision. It does not scan a separately hosted production environment.
- Dependency audit and vulnerability results depend on the advisories available to each tool at scan time. Investigate applicability and fixed versions before changing packages.
- These tools can produce false positives and miss issues. Review each relevant finding and document exclusions rather than blindly suppressing alerts.
- Never expose the CI-only key, real user data, credentials, or session tokens in logs or reports. Do not run active or destructive scans against a production system without explicit authorisation.

## Suggested evidence for the university report

For each tool, retain the workflow run date, tool and scanner versions, findings by severity, selected examples, remediation decisions, and the post-remediation scan result. Distinguish **scan completed**, **finding confirmed**, **finding fixed**, and **risk accepted**. Do not claim the system is vulnerability-free based only on a clean scan.


## Separate runtime-image experiment

The workflow `.github/workflows/runtime-image-experiment.yml` is experimental and runs only for its branch, relevant pull requests, or manual dispatch. It builds the unchanged production image as a baseline and a separate `Dockerfile.runtime-experiment` using a Chainguard Python 3.12 builder and minimal runtime. It runs application/importer checks and compares Trivy reports. A previous Distroless Python 3.13 trial passed the basic runtime checks but increased the distinct High CVE count from 8 to 10, so it was not selected. The current Chainguard trial preserves Python 3.12 and is pending scan/runtime verification. This experiment does **not** change the normal production build or Compose image.
