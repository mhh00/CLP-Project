# Security Remediation Log

**Project:** Secure IT Helpdesk Management System  
**Purpose:** Keep an auditable record of security-scanner findings, the code changed, why it was flagged, the replacement, and the retest results. Update this document with every remediation.  
**Started:** 26 October 2026  
**Working branch:** `feature/security-scanning`  
**Status:** Changes in this log are on the working branch until the follow-up pull request is merged into `main`.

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

Other Bandit findings remain in the baseline. In particular, three B310 findings concern `urllib.request.urlopen` usage in local test helpers. Review their URL validation and intended test-only use separately; do not ignore them without an explicit rationale.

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

## 5. Trivy — High-severity operating-system package findings (under investigation)

**Initial scan:** Trivy 0.76.1, scanning the built `secure-it-helpdesk:ci` image based on Debian 13.7. The report showed **44 affected package records across 8 distinct CVEs**, all classified High by Trivy; no Critical package findings were present in that report. The report did not list fixed versions for these package records.

| CVE | Package group identified by Trivy | Review notes |
|---|---|---|
| CVE-2026-76642 | util-linux and related packages | Debian tracker listed Trixie as vulnerable/no DSA at review time; fixed in newer development-suite packages |
| CVE-2026-78408 | util-linux and related packages | Debian tracker listed Trixie as vulnerable/no DSA at review time |
| CVE-2026-78409 | util-linux and related packages | Debian tracker listed Trixie as vulnerable/no DSA at review time |
| CVE-2026-78410 | util-linux and related packages | Debian tracker listed Trixie as vulnerable/no DSA at review time |
| CVE-2026-54369 | `libacl1` | Debian tracker listed Trixie as vulnerable; the fix was in ACL 2.4.0 at review time |
| CVE-2025-69720 | ncurses libraries and tools | Debian tracker listed Trixie as vulnerable/no DSA at review time |
| CVE-2026-16742 | `libsystemd0`, `libudev1` | Debian tracker listed Trixie as vulnerable/postponed or no DSA at review time |
| CVE-2026-9538 | `perl-base` | Debian tracker listed the Trixie issue as postponed at review time |

Sources checked on 26 October 2026:

- [Debian util-linux tracker](https://security-tracker.debian.org/tracker/source-package/util-linux) — status for the four util-linux CVEs.
- [Debian ACL CVE-2026-54369 tracker](https://security-tracker.debian.org/tracker/CVE-2026-54369).
- [Debian ncurses CVE-2025-69720 tracker](https://security-tracker.debian.org/tracker/CVE-2025-69720).
- [Debian systemd tracker](https://security-tracker.debian.org/tracker/source-package/systemd).
- [Debian Perl CVE-2026-9538 tracker](https://security-tracker.debian.org/tracker/CVE-2026-9538).

### Why no Dockerfile package downgrade was made

These results concern packages provided by the Debian-based Python image, not Python dependencies audited by `pip-audit`. As recorded by Debian at review time, the affected Trixie packages did not all have stable-release fixes; some listed fixes were in newer development suites, and some issues were postponed or marked no-DSA. Moving a production image to an unstable distribution solely to reduce scanner findings would be an unjustified compatibility and maintenance risk.

The application container already runs as UID/GID 10001, drops Linux capabilities, and enables `no-new-privileges`. These controls reduce some post-compromise opportunities but do **not** make the CVEs disappear or prove that they are unexploitable.

### Next action

- [x] Record the CVE and package groups from Trivy's report.
- [x] Check Debian's official tracker status.
- [ ] Recheck when the next approved Debian/Python base-image update is available.
- [x] Rebuilt/scanned the current image in CI and compared the report: the same 44 High package records across 8 CVEs remain. No safe stable-base fix was available for all reported issues at review time; changing to a development distribution was not attempted.
- [ ] For each residual finding, document reachability/applicability and any approved risk decision; do not suppress it just to obtain a green scan.

---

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

[PR #7 workflow run](https://github.com/mhh00/CLP-Project/actions/runs/40277734001) completed successfully.

- [Python report artifact](https://github.com/mhh00/CLP-Project/actions/runs/40277734001/artifacts/12631070251): Bandit **0 High / 3 Medium / 24 Low**; pip-audit found no known vulnerable dependencies across 28 dependencies.
- [Trivy report artifact](https://github.com/mhh00/CLP-Project/actions/runs/40277734001/artifacts/12630728511): still **44 High package records across 8 CVEs**, no Critical package findings; these remain open for applicability review and safe base-image updates.
- [ZAP report artifact](https://github.com/mhh00/CLP-Project/actions/runs/40277734001/artifacts/12630399383): **0 High / 0 Medium / 3 Low / 6 Informational**. CSP `unsafe-inline`, Google Fonts SRI, and missing Permissions Policy findings are gone. Remaining Low alerts are COEP, COOP, and CORP headers; the remaining informational findings need periodic review.
- Application security/CSRF smoke test: passed.
- Importer regression tests: passed.
- Local-only Nginx hardening regression test: passed rate-limit/recovery, request-size limit, slow-client timeouts, and connection-limit checks. It also verified strict CSP and Permissions Policy on Nginx-generated 429 and 413 responses.


The scanning workflow is `.github/workflows/security-scanning.yml`. It runs Bandit, pip-audit, Trivy filesystem/image scans, the application security/CSRF smoke test, and OWASP ZAP Baseline against a temporary local Docker Compose instance.

Initial scan results (26 October 2026):

- [GitHub Actions run](https://github.com/mhh00/CLP-Project/actions/runs/40276384294)
- [Python report artifact](https://github.com/mhh00/CLP-Project/actions/runs/40276384294/artifacts/12630716031)
- [Trivy report artifact](https://github.com/mhh00/CLP-Project/actions/runs/40276384294/artifacts/12630751137)
- [ZAP report artifact](https://github.com/mhh00/CLP-Project/actions/runs/40276384294/artifacts/12630296568)

The first baseline result was: Bandit 1 High / 3 Medium / 24 Low; pip-audit found no known vulnerable dependencies; ZAP reported 9 warning types and no `FAIL` alerts; Trivy reported 44 High-severity package records across 8 CVEs and no Critical package findings.

**Important:** a successful workflow means the scanner and smoke-test commands completed. It does not mean the system is vulnerability-free. Update this log with actual retest outcomes after the next workflow run.
