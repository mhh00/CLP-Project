# CSRF, CSP, and Browser Security Headers

## Implemented controls

- **CSRF protection:** unsafe `/api/` requests (`POST`, `PUT`, `PATCH`, and `DELETE`) must include the `X-CSRF-Token` header. The token is stored in the signed Flask session and issued by `GET /api/csrf-token`. The shared `frontend/security.js` helper fetches and attaches it to same-origin API mutations. It refreshes a stale token once after a CSRF rejection. Login is protected too; a successful login replaces the session, and the client clears its cached token after login/logout.
- **Content Security Policy:** Nginx sets a policy that defaults content to the same origin, permits the existing Google Fonts stylesheet/font hosts, blocks plugin/object content, restricts form submissions, and prevents framing. Inline JavaScript is not allowed by the policy. The current UI uses inline style attributes, so `style-src` allows inline styles; that exception does not apply to scripts.
- **Clickjacking protection:** `X-Frame-Options: DENY` plus CSP `frame-ancestors 'none'`.
- **MIME-sniffing protection:** `X-Content-Type-Options: nosniff`.

Security headers are applied in the main Nginx server and repeated on its custom rate-limit and request-size error locations because Nginx does not inherit parent `add_header` directives when a child location defines its own headers.

## Automated smoke test

Run the app through the Nginx entrypoint, not the private Flask container port:

```powershell
docker compose up -d --build
python backend/test_security_controls.py --base-url http://127.0.0.1:8080
```

The script checks reachability, the three required response-header protections, the CSP's script restrictions, delivery of the shared frontend helper, CSRF token issuance, rejection of a mutation without a token, acceptance with a valid token, and CSRF protection on login. It uses a fresh cookie jar and does not change tickets or require user credentials.

For coverage of headers on Nginx-generated error responses as well, run the existing loopback-only hardening suite:

```powershell
python backend/test_nginx_hardening.py
```

That extended test sends a local request burst, one oversized body, slow-client probes, and a concurrent-connection probe. Run it only against the local Docker stack; it is intentionally not suitable for a public deployment. It now checks CSP, framing, and MIME-sniffing headers on the Nginx-generated 429 and 413 responses.

## Manual regression checklist

After the smoke test passes, sign in through the browser and verify:

1. Employee login, ticket submission, viewing tickets, comments/attachments, and logout.
2. IT Support ticket queue, assignment/status/priority changes, AI severity assessment, and AI feedback.
3. Administrator re-authentication, User Management actions, audit log viewing, and export.
4. Browser DevTools Console shows no CSP violations for legitimate page resources or inline event handlers.
5. A cross-site page cannot submit an authenticated mutation without the token.

## Results record

- Automated HTTP smoke test: **pending execution on the local Docker deployment**.
- Functional regression checks: **pending manual verification**.
- A passing smoke test confirms the tested response headers and backend CSRF checks; it does not replace the browser workflow checks above or prove that the system is secure against every attack.
