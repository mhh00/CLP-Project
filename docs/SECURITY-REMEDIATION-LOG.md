# Security Remediation Log

**Project:** Secure IT Helpdesk Management System  
**Purpose:** Keep an auditable record of security-scanner findings, the code changed, why it was flagged, the replacement, and the retest results. Update this document with every remediation.  
**Started:** 26 October 2026  
**Working branch:** `feature/security-scanning`  
**Status:** Bandit B324 and the targeted ZAP remediations were merged via PR #7; the Trivy runtime inventory via PR #9; and the loopback-only test-client remediation for Bandit B310 via PR #10. The PR #10 Python, Trivy, and ZAP CI jobs passed. The eight OS-package CVEs remain open; image alternatives are for evaluation only and have not been adopted for production.

## 1. Bandit B324 — SHA-1 used for a deterministic dataset split

**File:** `backend/ai/import_labeled_tickets.py`, function `bucket()`  
**Initial finding:** Bandit 1.9.4 reported B324, High severity / High confidence, at line 76. The initial scan reported 1 High, 3 Medium, and 24 Low findings across about 9,884 lines.

### Original code

```python
return int(hashlib.sha1(key.encode("utf-8")).hexdigest()[:8], 16) / 0xFFFFFFFF
```

### What it does

The function hashes a ticket or scenario key and turns the first eight hexadecimal characters into a stable number between 0 and 1. The importer uses this value to decide the training/test split, so re-importing the same ticket keeps it on the same side of the split. It is not a password hash, token, signature, or security integrity check.

### Why Bandit flagged it

SHA-1 is considered weak for security-sensitive cryptographic uses and is unsuitable for new security controls. Bandit sees a call to SHA-1 and cannot infer from the surrounding data-splitting logic that the digest is not being used as a security control.

### Replacement code

```python
return int(hashlib.sha1(key.encode("utf-8"), usedforsecurity=False).hexdigest()[:8], 16) / 0xFFFFFFFF
```

### Why the replacement is better

Python's `usedforsecurity=False` argument explicitly marks this digest as non-security use. The digest calculation and the dataset split stay the same, so existing split behavior remains deterministic. It does **not** replace or weaken security-related hashing elsewhere in the application; model-file integrity uses SHA-256.

### Retest

**Verified by [PR #7 workflow run 40277734001](https://github.com/mhh00/CLP-Project/actions/runs/40277734001):** the Bandit B324 regression assertion passed. The new Bandit report contains no High-severity finding; the remaining Medium findings are three B310 warnings in test helpers and are documented for separate review. The importer regression test passed.

- [x] Source changed on the working branch.
- [x] Confirm B324 disappears from the next Bandit report; verified in the PR #7 retest run.
- [x] Run importer regression tests; `docker compose exec -T app python -m unittest ai.test_import_labeled -v` passed in CI.
- [x] Record the new Bandit counts: 0 High, 3 Medium, 24 Low across 9,917 lines. pip-audit found 0 known vulnerabilities across 28 dependencies.

Other Bandit findings remain in the baseline. Before the B310 follow-up below, the report contained three B310 findings in local integration test scripts.

### Follow-up Bandit B310 — URL openers in local security-test helpers

**Affected files:** `backend/test_login_rate_limit.py`, `backend/test_nginx_hardening.py`; new shared helper `backend/local_http_test_client.py`; unit test `backend/test_local_http_test_client.py`.

#### Original code

The two test scripts used this pattern (three flagged call sites in total):

```python
with urllib.request.urlopen(request, timeout=5) as response:
    status = response.status
    headers = response.headers
    body = response.read()
```

#### What it does and why Bandit flagged it

`urllib.request.urlopen()` opens a URL through registered URL handlers. Depending on the URL and handlers available, this API can support schemes beyond plain HTTP. Bandit B310 flags the call because a URL opener used with an unrestricted URL can unintentionally open a local file or another non-HTTP resource. In the login lockout script, an arbitrary `--base-url` could also point destructive test traffic at a non-local service; in the Nginx test, URL validation existed separately but the request helper still used the generic opener.

#### Replacement code

The shared helper validates the URL before each request and uses `http.client.HTTPConnection`, which is an HTTP-only client:

```python
parsed = urlsplit(url)
if (
    parsed.scheme.lower() != "http"
    or parsed.hostname not in {"127.0.0.1", "::1"}
    or parsed.username is not None
    or parsed.password is not None
):
    raise ValueError(
        "Safety stop: tests accept only http://127.0.0.1 or http://[::1] URLs."
    )

connection = http.client.HTTPConnection(
    parsed.hostname,
    parsed.port or 80,
    timeout=timeout,
)
```

The shared helper sends the method, path, body, and headers, then returns the HTTP status, headers, and response bytes. This preserves the tests' need to observe expected HTTP 400, 401, 429, and 413 responses without relying on `HTTPError` exceptions.

#### Why the replacement is better

- It accepts only plain HTTP to the numeric IPv4/IPv6 loopback addresses; HTTPS, FTP, file URLs, hostnames, and non-loopback addresses are rejected.
- The login test now validates `--base-url` before it waits or sends any test requests, so it cannot intentionally direct the lockout test at a public host.
- The Nginx test uses the same guard in both the CLI preflight and the HTTP helper, keeping its request path consistently local-only.
- A standard-library regression test verifies URL rejection and confirms that an HTTP 429 response and its headers are still returned correctly.
- CI now checks that B310 does not return in either guarded test file.

#### Retest status

**Verified by [PR #10 workflow run 40281473245](https://github.com/mhh00/CLP-Project/actions/runs/40281473245), merged into `main` at commit `3474a30a0a3b`.** The Bandit/pip-audit job passed: the report contains 0 High, 0 Medium, and 24 Low findings overall; B310 is absent from both guarded scripts; `backend/test_local_http_test_client.py` passed; and pip-audit found no known vulnerabilities across 28 dependencies. The Trivy and ZAP jobs also completed successfully. The image findings and remaining ZAP Low alerts are still open as documented below.

---

## 2. ZAP Medium — Content Security Policy permits inline styles

**File:** `deploy/nginx.conf`  
**Initial finding:** ZAP Baseline 2.17.0 reported “CSP: style-src unsafe-inline” (Medium risk) on the root page and on ZAP's generated test requests.

### Original policy

```text
default-src 'self'; base-uri 'self'; object-src 'none'; frame-ancestors 'none'; form-action 'self'; script-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com data:; img-src 'self' data: blob:; connect-src 'self' https://fonts.googleapis.com https://fonts.gstatic.com; frame-src 'none';
```

### Why it was flagged

The `'unsafe-inline'` source allows inline style attributes and style blocks. Allowing inline styles makes it harder to use the Content Security Policy as a strict boundary and can increase the options available to injected content.

### Related original JavaScript

**File:** `frontend/script-ticket.js`

```javascript
imagePreview.style.cursor =
    "pointer";
```

### What changed

That JavaScript assignment was removed. The element already uses the `attachment-preview` CSS class, whose stylesheet sets `cursor: pointer`, so the inline style mutation was redundant.

The Google Fonts stylesheet was also removed from the HTML pages; see section 3.

### Replacement policy

```text
default-src 'self'; base-uri 'self'; object-src 'none'; frame-ancestors 'none'; form-action 'self'; script-src 'self'; style-src 'self'; style-src-attr 'none'; font-src 'self' data:; img-src 'self' data: blob:; connect-src 'self'; frame-src 'none';
```

This policy is applied to the normal Nginx server response and to Nginx's custom rate-limit and request-too-large error responses.

### Why the replacement is better

- Inline scripts are still blocked by `script-src 'self'`.
- Stylesheets can be loaded only from the same origin.
- `style-src-attr 'none'` expressly blocks style attributes in browsers supporting this CSP directive.
- The redundant JavaScript style mutation was removed rather than permitting inline styles just to accommodate it.
- The policy no longer trusts the external Google Fonts origin.

### Retest

**Verified by [PR #7 ZAP report](https://github.com/mhh00/CLP-Project/actions/runs/40277734001/artifacts/12630399383):** the scan has no High or Medium alerts, and no longer reports the `style-src unsafe-inline` alert. Manual visual testing of every page is still recommended before release.

- [x] Nginx CSP changed on the working branch.
- [x] Security-control smoke test now checks the exact script/style directives and requires `style-src-attr 'none'`.
- [x] Nginx hardening test now checks the strict CSP for normal responses and error responses.
- [x] The PR #7 ZAP report no longer reports “CSP: style-src unsafe-inline”.
- [ ] Verify image attachment preview, login, dashboards, ticket pages, audit pages, and administrator pages still render correctly.

---

## 3. ZAP Medium — External Google Fonts stylesheet has no Subresource Integrity

**Affected files:** `frontend/admin-dashboard.html`, `frontend/admin-reauth.html`, `frontend/audit-logs.html`, `frontend/dashboard.html`, `frontend/index.html`, `frontend/login.html`, `frontend/ticket-details.html`, `frontend/user-management.html`, and `frontend/style.css`.

### Original HTML

```html
<link
    href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap"
    rel="stylesheet"
>
```

(The exact line wrapping differs between pages.)

### Why it was flagged

The stylesheet was served by a third-party origin without an `integrity` attribute. Subresource Integrity lets a browser verify that a fetched script or stylesheet matches an expected cryptographic hash. Google Fonts CSS can vary based on the requesting browser and can change over time, so attaching a fixed integrity value to the API stylesheet is brittle.

### What changed

The external Google Fonts stylesheet and its `preconnect` hints were removed from the eight HTML pages. The body font stack in `frontend/style.css` was changed from:

```css
font-family: "Inter", sans-serif;
```

to:

```css
font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
```

### Why the replacement is better

The interface no longer needs to fetch a font stylesheet from an external origin, and font/style CSP rules can remain same-origin. If Inter is installed on the device it is used; otherwise a system UI font is selected. The visible typography may differ slightly on devices without Inter, so the pages should be checked visually.

This change removes the external dependency rather than pretending that an integrity hash is reliable for a browser-dependent stylesheet. If the project later requires identical typography on every device, a separately reviewed, legally redistributable local font file can be added and versioned with the project.

### Retest

**Verified by [PR #7 ZAP report](https://github.com/mhh00/CLP-Project/actions/runs/40277734001/artifacts/12630399383):** the Google Fonts Subresource Integrity alert is gone. The layout has not been visually inspected on every page yet.

- [x] External Google Fonts tags removed from the listed pages.
- [x] Font and connect sources removed from CSP.
- [x] The PR #7 ZAP report no longer reports “Sub Resource Integrity Attribute Missing” for Google Fonts.
- [ ] Compare layout and text wrapping on login, submit ticket, dashboard, ticket details, audit logs, and admin pages.

---

## 4. ZAP Low — Permissions Policy header missing

**File:** `deploy/nginx.conf`

### Before

There was no `Permissions-Policy` response header.

### After

```nginx
add_header Permissions-Policy "camera=(), microphone=(), geolocation=()" always;
```

The header is included for normal responses and Nginx's custom error responses.

### Why it was flagged

Without an explicit policy, the browser's permission model for these features is not restricted by this response header.

### Why the replacement is better

The application does not need the browser's camera, microphone, or geolocation APIs to handle IT support tickets, so the header denies those capabilities to the page. The `always` parameter makes Nginx include it on error responses too.

### Retest

**Verified by [PR #7 ZAP report](https://github.com/mhh00/CLP-Project/actions/runs/40277734001/artifacts/12630399383):** “Permissions Policy Header Not Set” is no longer reported. The Nginx hardening regression test also passed on normal, rate-limit, oversized-request, slow-client, and concurrent-connection scenarios.

- [x] Nginx configuration changed on the working branch.
- [x] `backend/test_security_controls.py` now requires the header to disable these three features.
- [x] `backend/test_nginx_hardening.py` now checks the header on normal/error responses.
- [x] The PR #7 ZAP report no longer reports “Permissions Policy Header Not Set”.

---

## 5. Trivy — High-severity operating-system package findings

**Status: open; applicability assessed 26 October 2026. No Dockerfile/base-image change was made in this pass.**

### Scanner evidence

The [latest main-branch scan](https://github.com/mhh00/CLP-Project/actions/runs/40278340952) built `secure-it-helpdesk:ci` with the official `python:3.12-slim` base, which resolved to Debian **13.7 (Trixie)** and Python 3.12.15. Trivy 0.76.1 reported **44 affected installed-package records across 8 distinct CVEs**: 44 High severity, zero Critical package findings. Several package rows belong to the same source-level CVE, so 44 rows does not mean 44 different vulnerabilities.

The latest image report is available as the [Trivy artifact from the main scan](https://github.com/mhh00/CLP-Project/actions/runs/40278340952/artifacts/12631041390).

| CVE | Package records reported | Vulnerability / affected component | Debian stable status at review |
|---|---:|---|---|
| CVE-2026-76642 | 9 | util-linux mount-helper failure handling and privileged post-mount hooks | Trixie marked vulnerable / no DSA; fixed in newer development releases |
| CVE-2026-78408 | 9 | util-linux `nsenter --join-cgroup` cgroup-migration authority | Trixie marked vulnerable / no DSA; fixed in newer development releases |
| CVE-2026-78409 | 9 | util-linux `X-mount.subdir` detached-tree symlink resolution | Trixie marked vulnerable / no DSA; fixed in newer development releases |
| CVE-2026-78410 | 9 | util-linux restricted bind-mount source handling | Trixie marked vulnerable / no DSA; fixed in newer development releases |
| CVE-2026-54369 | 1 | `libacl1` path-based ACL functions and symlink traversal | Trixie vulnerable / no DSA; fix listed in newer development release |
| CVE-2025-69720 | 4 | ncurses `infocmp` stack buffer overflow | Trixie vulnerable / no DSA; fixed in newer development release |
| CVE-2026-16742 | 2 | systemd-homed local privilege escalation | Trixie vulnerable / no DSA; fixed in newer development release |
| CVE-2026-9538 | 1 | Perl `Archive::Tar` memory exhaustion | Trixie marked vulnerable / postponed at review |

The row counts match Trivy's inventory: 36 util-linux package records (nine package names repeated across four CVEs), one ACL record, four ncurses records, two systemd-library records, and one Perl record.

### Applicability and runtime exposure

This is an applicability assessment, **not a claim that Trivy's findings have been fixed**.

- **util-linux (36 package records / four CVEs):** the image inventory includes `/usr/bin/mount`, `/usr/bin/nsenter`, `libmount1`, `libblkid1`, and related util-linux packages. The container startup command invokes database initialization/migrations and Gunicorn; no `mount` or `nsenter` command is part of the normal application startup path. The Compose app service runs as UID/GID 10001, drops all Linux capabilities, and sets `no-new-privileges:true`. Those controls reduce the practical privilege-escalation path for the normal app process, but the affected binaries/libraries remain installed, so these findings remain open.
- **ACL (`libacl1`):** Trivy identifies the vulnerable library package. The advisory involves pathname-based ACL functions called by a privileged process with an attacker-controlled path. The helpdesk does not call the affected native ACL functions as part of its normal ticket-handling path, and the application process runs unprivileged with no Linux capabilities. This reduces exposure but is not a patch to the library.
- **ncurses:** the image contains `/usr/bin/infocmp`, the command named in the advisory, as well as ncurses libraries. The helpdesk startup path does not invoke `infocmp` or parse untrusted terminal descriptions. The command/package is still present in the image, so the Trivy finding remains open until an approved package fix or image change removes the affected component.
- **systemd-homed:** Trivy reports two records for `libsystemd0` and `libudev1`. The vulnerability description concerns the `systemd-homed` service, but that service/package does not appear in the image's installed-package inventory; only the two libraries are listed. The PR #9 runtime inventory also searched the built image and confirmed that no `systemd-homed` executable exists. This supports a likely source-package attribution/applicability issue, not a verified exploitable path in the helpdesk. Keep the Trivy rows visible and treat applicability as likely-not-applicable pending review; do not suppress them silently.
- **Perl `Archive::Tar`:** the report maps this CVE to `perl-base`, but the installed-file inventory does not list `Archive/Tar.pm`, and a separate `perl-modules` package is not listed. The PR #9 runtime inventory searched the built image and confirmed that `Archive/Tar.pm` is absent. The vulnerable module therefore appears absent from this image. Treat the finding as likely not applicable pending review of the advisory/package mapping, rather than describing it as fixed.

### Why the Dockerfile was not changed

On 26 October 2026, Debian's official tracker still listed the affected **Trixie stable** versions as vulnerable, no-DSA, or postponed for these advisories; fixed versions were listed in newer development releases for the relevant packages. Updating the tag or running `apt-get upgrade` cannot be relied on to remove these specific findings while the stable repository has no fixed version. Switching to Debian's development distribution or mixing packages from a different Debian release would introduce compatibility and support risks for the Python/scikit-learn AI image.

No package was forcibly removed, no vulnerable package was manually overwritten, and no Trivy finding was suppressed. Those actions could break the Python runtime or package ownership metadata without proving that the remaining CVEs were addressed.

### References checked on 26 October 2026

- [Debian util-linux CVE tracker](https://security-tracker.debian.org/tracker/source-package/util-linux) — CVE-2026-76642, CVE-2026-78408, CVE-2026-78409, and CVE-2026-78410.
- [Debian ACL CVE-2026-54369 tracker](https://security-tracker.debian.org/tracker/CVE-2026-54369).
- [Debian ncurses CVE-2025-69720 tracker](https://security-tracker.debian.org/tracker/CVE-2025-69720).
- [Debian systemd CVE tracker](https://security-tracker.debian.org/tracker/source-package/systemd).
- [Debian Perl CVE-2026-9538 tracker](https://security-tracker.debian.org/tracker/CVE-2026-9538).

### Decision / next action

- [x] Confirmed the same eight CVEs are present in the latest main-branch image scan.
- [x] Checked official Debian tracker status for the affected source packages.
- [x] Recorded how the findings map to the components installed in the image and the current non-root/capability restrictions.
- [x] Directly checked the built image in [PR #9 workflow run](https://github.com/mhh00/CLP-Project/actions/runs/40279421479): UID/GID 10001 was confirmed; `/usr/bin/mount`, `/usr/bin/nsenter`, and `/usr/bin/infocmp` were present; `Archive/Tar.pm` and `systemd-homed` were absent. Evidence is in the [Trivy artifact](https://github.com/mhh00/CLP-Project/actions/runs/40279421479/artifacts/12631751838).
- [ ] Monitor the Debian Trixie security tracker and rebuild with supported fixed packages when published.
- [ ] If a future runtime-minimization project is considered, build and regression-test a minimal runtime image in a separate change rather than deleting essential packages from this production image.
- [ ] For residual CVEs, record a manager/supervisor-approved risk decision if the system must be demonstrated before stable fixes are available.

The non-root UID, `cap_drop: ALL`, and `no-new-privileges:true` reduce some exploitation paths but do not remediate or erase the OS vulnerability findings. Until a package update, applicability confirmation, or approved risk decision is recorded, the remaining Trivy CVEs must be shown as open in the university report.


### Experimental candidate — Alpine-based Python 3.12 (PR #13; not production)

**Status: pending validation.** This is an experiment only; the current production image on `main` remains unchanged.

A simple switch to `python:3.12-slim-bookworm` was not selected because Debian's official trackers still mark the reported util-linux, ncurses, ACL, systemd and Perl issues as vulnerable in Bookworm. The candidate in [PR #13](https://github.com/mhh00/CLP-Project/pull/13) instead uses the official `python:3.12-alpine3.24` image variant.

Alpine uses musl rather than glibc. PyPI lists musllinux wheels for pandas and SciPy, but the current scikit-learn CPython 3.12 wheel listing does not show a musllinux wheel, so a source build may be necessary. The candidate Dockerfile temporarily installs compiler/build dependencies, explicitly retains native runtime libraries, then removes the build toolchain. This approach is not considered successful until CI confirms the resulting image builds and runs correctly.

Required evidence before any production decision:

- [ ] Build the image and verify Python dependencies install successfully under musl.
- [ ] Confirm the severity model trains during the image build, loads at runtime, and makes a prediction.
- [ ] Pass the application security/CSRF smoke test, importer regression test, and local-only Nginx hardening test.
- [ ] Capture a fresh Trivy image report and compare High/Critical findings, package inventory, and image size with the Debian baseline.
- [ ] Confirm the runtime identity remains UID/GID 10001 and the database initialization/migration and Gunicorn startup continue to work.


**Results from manual run [40287997161](https://github.com/mhh00/CLP-Project/actions/runs/40287997161) on commit `9471ecc`** (also the automatic PR run [40286544537](https://github.com/mhh00/CLP-Project/actions/runs/40286544537), both successful):

- Image build: succeeded. The Alpine image `secure-it-helpdesk:ci` reports OS `alpine 3.24.3`; the build ran `train_severity_model.py --fast` and completed.
- Application tests (ZAP job): application security/CSRF smoke tests, importer regression tests and local-only Nginx hardening tests all passed.
- Bandit and pip-audit: passed.
- Trivy image scan (`vuln` scanner, `os,library`, severity HIGH,CRITICAL): **0 High and 0 Critical records**. The image contains 44 OS packages and 30 Python packages. Image size reported by Trivy is 567,344,640 bytes (about 541 MiB).
- ZAP baseline: **0 High, 0 Medium**. Three Low alerts remain: COEP, COOP and CORP headers (the same three as on `main`). Informational: 1 Low-risk and 5 Medium-risk informational types.

**Limitations:**
- The Debian baseline image size is not recorded in this log, so the size comparison is not yet possible.
- The Trivy finding counts apply to the scanner database at scan time (2026-10-26). A later database update could change them.
- Runtime model loading, the runtime UID/GID for this image, volume permissions and Compose networking have not yet been verified for this candidate.
- The Trivy package inventory was not compared package-by-package with the Debian baseline in this pass.

**Runtime validation and image-size comparison (run [40290431812](https://github.com/mhh00/CLP-Project/actions/runs/40290431812) on commit `db48dee`; all jobs successful):**

- Image size (Docker reported bytes): candidate `secure-it-helpdesk:ci` **555,630,612** (about 530 MiB); `main` baseline `secure-it-helpdesk:baseline` **502,239,471** (about 479 MiB). The candidate is **53,391,141 bytes (about 51 MiB, about 10.6%) larger**. The earlier Trivy metadata figure of 567,344,640 bytes uses a different measure and is not comparable to these values.
- Model integrity and prediction inside the candidate image as UID/GID 10001: the SHA-256 matches the `.sha256` file, and a test ticket was classified (High, confidence 0.518, `needsReview` true).
- Running Compose stack: the app process runs as UID/GID 10001; the instance volume is writable; a prediction returned Medium (confidence 0.465).
- `docker compose config`: the app runs as `10001:10001` and publishes no host ports.
- Trivy image scan on this commit: **0 High and 0 Critical** records; 44 OS and 30 Python packages.
- ZAP baseline on this commit: 0 High and 0 Medium alerts; the same three Low alerts (COEP, COOP, CORP).
- Bandit: 24 Low findings. The workflow's Bandit and pip-audit job passed.

**Assessment:** the candidate passes the build, model, runtime and application checks, and it removes the 44 High Debian OS-package records from the scan. It is **larger** than the baseline by about 51 MiB, which should be weighed when deciding whether to adopt it. The remaining decision is a supervisor or project-owner judgement on whether a verified reduction in findings justifies a larger image on musl; no merge is recommended until that decision is recorded.

**Decision status:** pending human review. The candidate is not merged. The Alpine size increase has been recorded and should be explained or accepted before the PR leaves draft.

No base-image candidate is to be merged or deployed until the evidence is reviewed. If the build fails, tests regress, or the reduction in relevant findings is not material, retain the current image and record the experiment as unsuccessful rather than suppressing Trivy findings.

---

### Alternative runtime images evaluated (PR #11, not adopted)

Branch `experiment/minimal-runtime-image` tested minimal, shell-less base images as alternatives to Debian and Alpine. None was adopted; the Alpine candidate in PR #13 is the production image on `main`. The branch is retained only as evidence and was not merged.

- **Candidate A, Distroless Python 3.13 / Debian 13** ([run 40283850332](https://github.com/mhh00/CLP-Project/actions/runs/40283850332)): the image passed the functional checks (imports, non-root UID 10001, read-only root filesystem with Redis, homepage HTTP 200, empty-login HTTP 400, importer tests). The Trivy comparison against the Debian baseline was 44 High package records across 8 distinct High CVEs for the baseline, and 26 High package records across 10 distinct High CVEs for the candidate, with 0 Critical in both. The candidate had fewer package records but more distinct High CVEs, so it was **not selected**. Image size: 439,471,649 bytes against 502,239,473 bytes for the baseline.
- **Candidate B, Chainguard Python 3.12:** CI could not retrieve `cgr.dev/chainguard/python:3.12` (reported as not found), so the image was never built or scanned. The attempt is unresolved and is not evidence of incompatibility.
- **Candidate C, Distroless Python 3.11 / Debian 12:** the first runtime test failed because of a Python patch-version dependency mismatch (`async-timeout` missing for `redis.asyncio`). A fix was committed to the branch. The follow-up runtime experiment run on commit `fa5f6d5` ([run 40285980095](https://github.com/mhh00/CLP-Project/actions/runs/40285980095)) completed successfully. This log does not record a Trivy comparison for Candidate C, so no decision was made on it. It would also change the project from Python 3.12 to 3.11, so it was not pursued.

Outcome: the Alpine image merged in PR #13 is the production candidate because it removed the High-severity Debian OS package findings without introducing High or Critical findings in the scanner output, and it passed every functional, runtime and browser check listed above.

### Verification of the COEP, COOP and CORP change (run [40292524126](https://github.com/mhh00/CLP-Project/actions/runs/40292524126), commit `f2e98b5`)

**Change:** `deploy/nginx.conf` sends `Cross-Origin-Opener-Policy: same-origin`, `Cross-Origin-Embedder-Policy: require-corp` and `Cross-Origin-Resource-Policy: same-origin` on proxied responses and on the Nginx-generated 429 and 413 responses. The app loads no cross-origin resources (CSP restricts all content to `'self'`, and attachments are same-origin). `backend/test_nginx_hardening.py` now asserts the three headers on the error responses.

**Result:** the ZAP baseline on this commit reports **0 High, 0 Medium and 0 Low** alert types. The COEP, COOP and CORP alerts are gone. The remaining six entries are Informational only (1 Low-risk and 5 Medium-risk informational types), the same informational set reviewed above. All jobs in run 40292524126 passed, including the Nginx hardening tests.

**Manual browser check (candidate stack, Windows, local Docker Compose):** a PNG attachment (`image/png`, 50.6 KB) uploaded to a ticket rendered correctly in the ticket view after the change. The browser console on the ticket page showed no `Cross-Origin-Embedder-Policy`, `Cross-Origin-Resource-Policy` or blocked-resource errors during the same check. The PDF attachment preview also displayed correctly, and the admin page and the login and ticket-list pages showed no console alerts or blocked resources during the same session.

**End-to-end walkthrough on the Alpine candidate stack (Docker Compose, 127.0.0.1:8080):** the default administrator logged in and changed the password; an Employee account was created; the Employee logged in from a separate window and submitted two tickets, one with a PNG and one with a PDF attachment; both received an AI assessment; the administrator logged back in, verified the AI assessment, and resolved the ticket. No alerts or blocked-resource errors were observed during the walkthrough.

## 6. Other ZAP findings reviewed

The [PR #7 retest report](https://github.com/mhh00/CLP-Project/actions/runs/40277734001/artifacts/12630399383) contains **0 High, 0 Medium, 3 Low, and 6 Informational alert types**, with 62 checks reported as PASS. The three target alerts addressed above are absent. Remaining findings are reviewed below and were not automatically changed in this pass:

- **COEP / COOP / CORP missing:** defer until the app's browser, attachment-preview, and desktop WebView2 behavior has been checked. These policies can affect loading and opener behavior; choose each deliberately and regression-test before enforcing.
- **“Information Disclosure — Sensitive Information in URL”:** the report showed ZAP's generated test URL `/?password=ZAP&username=ZAP`. This appears to be scanner-generated probe data, not evidence that the application redirects real login credentials into the URL. Recheck the next report.
- **“Suspicious Comments”:** the evidence was section comments in frontend JavaScript, not a credential or secret.
- **“Storable and Cacheable Content”:** the cacheable instances were `robots.txt` and `sitemap.xml`; the application page and versioned assets had `no-cache` evidence. Reassess if future scans identify authenticated ticket or profile data as cacheable.

These classifications are observations, not blanket false-positive dismissals. Review changed evidence in the next ZAP report.

---

## 7. Scan workflow and evidence

### Remediation verification run — 26 October 2026

[PR #7 workflow run](https://github.com/mhh00/CLP-Project/actions/runs/40277734001) completed successfully. The follow-up [main-branch workflow run](https://github.com/mhh00/CLP-Project/actions/runs/40278340952) also completed successfully after PR #7 merged.

- [Python report artifact](https://github.com/mhh00/CLP-Project/actions/runs/40277734001/artifacts/12631070251): Bandit **0 High / 3 Medium / 24 Low**; pip-audit found no known vulnerable dependencies across 28 dependencies.
- [Trivy report artifact](https://github.com/mhh00/CLP-Project/actions/runs/40277734001/artifacts/12630728511): still **44 High package records across 8 CVEs**, no Critical package findings; these remain open for applicability review and safe base-image updates.
- [ZAP report artifact](https://github.com/mhh00/CLP-Project/actions/runs/40277734001/artifacts/12630399383): **0 High / 0 Medium / 3 Low / 6 Informational**. CSP `unsafe-inline`, Google Fonts SRI, and missing Permissions Policy findings are gone. Remaining Low alerts are COEP, COOP, and CORP headers; the remaining informational findings need periodic review.
- Application security/CSRF smoke test: passed.
- Importer regression tests: passed.
- Local-only Nginx hardening regression test: passed rate-limit/recovery, request-size limit, slow-client timeouts, and connection-limit checks. It also verified strict CSP and Permissions Policy on Nginx-generated 429 and 413 responses.


- PR #9 runtime inventory artifact: [Trivy runtime applicability output](https://github.com/mhh00/CLP-Project/actions/runs/40279421479/artifacts/12631751838) confirms `mount`, `nsenter`, and `infocmp` are present while `Archive/Tar.pm` and `systemd-homed` are absent.
- Latest main-branch scan artifacts: [Python reports](https://github.com/mhh00/CLP-Project/actions/runs/40278340952/artifacts/12630659567), [Trivy reports](https://github.com/mhh00/CLP-Project/actions/runs/40278340952/artifacts/12631041390), and [ZAP report](https://github.com/mhh00/CLP-Project/actions/runs/40278340952/artifacts/12630799476).

The scanning workflow is `.github/workflows/security-scanning.yml`. It runs Bandit, pip-audit, Trivy filesystem/image scans, the application security/CSRF smoke test, and OWASP ZAP Baseline against a temporary local Docker Compose instance.

### Follow-up verification — PR #10 (26 October 2026)

[PR #10 workflow run](https://github.com/mhh00/CLP-Project/actions/runs/40281473245) completed successfully, and [PR #10](https://github.com/mhh00/CLP-Project/pull/10) was merged into `main` at commit `3474a30a0a3b0a8b3842db5fe6b11ad433e1aedf`.

- **Bandit:** 0 High, 0 Medium, 24 Low findings overall. The targeted B310 regression assertion passed for both `backend/test_login_rate_limit.py` and `backend/test_nginx_hardening.py`; the loopback-only HTTP client unit test passed.
- **pip-audit:** no known vulnerabilities across 28 Python dependencies.
- **Trivy:** image scan still reports 44 High-severity installed-package records across 8 distinct CVEs and no Critical package findings. This is not a fix; the findings remain open.
- **ZAP:** 0 High, 0 Medium, 3 Low, and 6 Informational alert types. The remaining Low alerts are COEP, COOP, and CORP headers.
- **Application regression:** the security/CSRF smoke tests, importer regression tests, and local-only Nginx hardening tests passed.


Initial scan results (26 October 2026):

- [GitHub Actions run](https://github.com/mhh00/CLP-Project/actions/runs/40276384294)
- [Python report artifact](https://github.com/mhh00/CLP-Project/actions/runs/40276384294/artifacts/12630716031)
- [Trivy report artifact](https://github.com/mhh00/CLP-Project/actions/runs/40276384294/artifacts/12630751137)
- [ZAP report artifact](https://github.com/mhh00/CLP-Project/actions/runs/40276384294/artifacts/12630296568)

The first baseline result was: Bandit 1 High / 3 Medium / 24 Low; pip-audit found no known vulnerable dependencies; ZAP reported 9 warning types and no `FAIL` alerts; Trivy reported 44 High-severity package records across 8 CVEs and no Critical package findings.

**Important:** a successful workflow means the scanner and smoke-test commands completed. It does not mean the system is vulnerability-free. Update this log with actual retest outcomes after the next workflow run.
