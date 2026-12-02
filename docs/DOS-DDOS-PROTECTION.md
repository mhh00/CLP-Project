# DoS / DDoS protection

## What this adds

This project now uses layered controls instead of relying on login lockouts alone:

- **Nginx reverse proxy:** per-source rate zones — website `30r/s` with `burst=80 nodelay`, API `20r/s` with `burst=40 nodelay`, and login `5r/s` with `burst=20 nodelay` — plus `limit_conn connections_per_ip 50`, `client_header_timeout 10s`, `client_body_timeout 10s`, `send_timeout 30s`, `keepalive_timeout 15s`, and `client_max_body_size 6m`. The Flask request cap is also 6 MiB, while individual attachment files are limited to 5 MiB.
- **Flask-Limiter:** a sliding-window counter strategy, Redis-backed shared counters in the Docker deployment, broad per-IP defaults, and tighter limits for login, password changes, ticket creation, AI assessment, comments, and audit export.
- **Bounded application server:** Gunicorn worker/thread counts, a 30-second request timeout, request-header limits, keep-alive limit, and worker recycling.
- **Resource bounds:** Docker memory/CPU/PID limits for the app, proxy, and Redis. The app's existing 6 MiB Flask upload limit is retained. A root `.dockerignore` also keeps local secrets, SQLite databases, Python caches, and generated training exports out of the build context.
- **Safe client-IP handling:** the app trusts one forwarded address only in the Compose stack, where the app is private and Nginx overwrites `X-Forwarded-For` with its observed `$remote_addr`. On Windows Docker Desktop, Nginx may observe a Docker gateway or local proxy address (the tested setup showed `172.18.0.1` and `127.0.0.1` in different access paths), so different clients can share one rate-limit key and audit logs may show the gateway rather than the actual client. This is a Docker networking/proxy-path limitation, not proof that the original LAN client IP is being recovered. For an upstream reverse proxy, Nginx must be configured to trust only explicitly identified proxy CIDRs (for example, with `set_real_ip_from`) and must never trust arbitrary forwarded headers. See [the Windows deployment guide](PRODUCTION-DEPLOYMENT.md) for the observed behavior and testing steps.

Rate-limit rejections return HTTP 429. They are not written individually to the SQL audit table: a database write for every rejected request could itself become a resource-exhaustion vector. Nginx logs go to container stdout/stderr and can be collected by Docker.

## Run the protected local stack

From the repository root, with Docker Desktop/Docker Engine and the Compose plugin installed:

```bash
docker compose up --build -d
docker compose ps
docker compose logs -f nginx app redis
```

Open **http://localhost:8080**. The Flask/Gunicorn app and Redis do not publish host ports; Nginx is the only exposed service. SQLite and the generated Flask secret key are kept in the named `helpdesk_instance` volume.

For a production deployment, set a strong random `SECRET_KEY` in your environment or in an untracked `.env` file before starting Compose. Generate one with:

```bash
python -c "import secrets; print(secrets.token_urlsafe(64))"
```

Do not commit secrets. For a controlled LAN trial, bind Nginx to the intended server LAN address, restrict inbound access with the host firewall, and do not configure public router port forwarding. This deployment uses HTTP, so traffic between staff devices and the server is not encrypted; do not use it for sensitive real employee data unless the organisation approves the risk.

## Important DDoS boundary

Per-IP controls work well for noisy clients and many HTTP floods, but attackers can distribute requests across a large number of source IPs. Application code and a single Nginx instance cannot absorb a volumetric attack that saturates your Internet connection or hosting provider.

For an Internet-facing deployment, put the origin behind a managed DDoS-protection/CDN/WAF service (for example Cloudflare), enable its network- and HTTP-layer DDoS protections, and prevent direct access to the origin. If that service sits in front of Nginx, configure Nginx's real-IP handling using only that provider's published/trusted proxy ranges and keep edge rate limits enabled. **Do not trust arbitrary `X-Forwarded-For` headers** or set `TRUSTED_PROXY_COUNT` to an arbitrary number; incorrect proxy trust lets clients spoof IP addresses and bypass per-IP controls.

The current compose.yaml publishes host TCP port 8080 to Nginx's container port 80 using `8080:80`. This listens on the host's network interfaces; it is not loopback-only. The current Compose file does not use `NGINX_HTTP_PORT_MAPPING`, so setting that variable does not change the published port. For a controlled LAN trial, restrict inbound port 8080 with the host firewall to trusted LAN devices. Do not expose the service through public router port forwarding. HTTP provides no transport encryption.

The host-side port can be changed by editing the left-hand side of the Nginx `ports` mapping in `compose.yaml` (for example, `8090:80`) and applying the change with `docker compose up -d nginx`. Keep the container-side port at 80. Update the host firewall rule, browser URL, and any test `--base-url` to use the new host port. See the [Ubuntu deployment guide](LINUX-DEPLOYMENT.md) or [Windows deployment guide](PRODUCTION-DEPLOYMENT.md) for complete steps.

## Verified local test interpretation

The observed homepage burst (85 HTTP 200 and 35 HTTP 429 responses from 120 concurrent requests) is one measured result, not an exact count guaranteed by the limits. Nginx's leaky-bucket limiter replenishes the per-IP allowance over the duration of the test; `burst` sets the excess allowance and `nodelay` lets requests within that allowance through immediately. Small changes in request scheduling and test duration can change the exact split.

A GET to `/api/auth/login` does not test login validation. The endpoint accepts POST. GET should be checked for the expected method/path response, but login protection must be tested using JSON POST requests with deliberately incorrect passwords and a dedicated temporary Employee test account — never the real administrator account.

A sequence of 30 wrong-password POSTs at 0.4-second intervals should show initial 401 responses followed by 429 responses. The account's first timed lockout lasts 15 minutes; wait the full interval and then confirm the dedicated test user's correct password can log in again. Because the application also applies `20 per minute` and `300 per hour` to the login endpoint, later 429 responses may be generated by the application rate limiter rather than the account-lockout code. Read the JSON response body and `Retry-After` header to distinguish behavior.

On a local Docker Desktop run, request logs showing `172.18.0.1` mean Nginx is seeing the Docker bridge/gateway as the source. That makes the per-IP rate limit shared by local clients behind the same gateway; it is not a useful test of unique user IPs. Audit entries will be expected to show that same observed address in this local environment. Test actual client-IP preservation only on a deployment where Nginx receives real client addresses or is configured for a trusted proxy.

The Nginx rate-limit locations use internal status codes (418 for request-rate rejection and 419 for connection-limit rejection) that are converted to client-facing JSON HTTP 429 responses with `Retry-After: 5`. Nginx-generated 413 oversized-request responses are also JSON. Application-originated login lockout 429 responses keep their more specific message and lockout-specific retry time; general Flask-Limiter 429 responses use a 60-second retry hint. A retry hint is guidance, not a promise that a constantly active source will be admitted after exactly that interval.

## Configuration notes

- Local `python app.py` development defaults to `memory://` rate-limit storage. This is intentionally for single-process development only; limits are reset on restart and are not shared across workers.
- The Compose stack uses Redis for shared rate counters. Redis is private to the Compose network, memory-bounded, and configured with `noeviction` so rate-limit counters are not silently discarded under memory pressure.
- If Redis is unavailable, requests depending on rate limiting fail rather than silently disabling the controls. Monitor Redis health and memory.
- Default limits are intentionally much higher than costly-operation limits to avoid penalizing a shared office/NAT address. Tune them against observed normal traffic before production.
- Running `python app.py` binds to `127.0.0.1` by default. `FLASK_HOST=0.0.0.0` is an explicit opt-in for development on a LAN, but it bypasses the Nginx layer and should not be used for public exposure. The Compose image uses Gunicorn behind Nginx.
- These controls are rate/resource safeguards, not a guarantee against all DoS/DDoS attacks.

## Safe verification

Run the application-level rate-limit smoke test in a development environment after installing the backend requirements:

```powershell
cd backend
python test_dos_protection.py
```

The test sends only three requests to a temporary local test route and checks that excess requests receive a JSON HTTP 429 response. It does not simulate network traffic or test Nginx/edge capacity.

Run the Nginx-only integration tests while the Compose stack is running:

```powershell
python test_nginx_hardening.py --base-url http://127.0.0.1:8080
```

This local-only test checks homepage 429 responses and recovery, a 6 MiB + 1 byte request (expected 413), 10-second slow-header/body timeouts using four partial connections, and the 50 concurrent-request cap using 52 local partial-body connections. It refuses non-loopback URLs; keep it local and close other localhost browser tabs while it checks the connection cap.

To verify the real POST-only login endpoint, use a dedicated temporary Employee account (never the real Administrator account):

```powershell
python test_login_rate_limit.py --base-url http://127.0.0.1:8080
```

The test first checks that GET `/api/auth/login` responds with 405, then sends 30 deliberately wrong-password POSTs at 0.4-second intervals. It intentionally locks the dedicated test account for 15 minutes. Wait the full 15 minutes before choosing its recovery check and entering the correct password. Expected behavior is initial 401s followed by 429s; requests after the first 20 per minute can be rejected by Flask-Limiter before the login function runs. Do not use the real admin account. The rate-limit test should be run again after rebuilding the updated image.

After starting Compose:

1. Check `docker compose ps` and confirm the app and Redis services are healthy. Run `docker compose exec nginx nginx -t`.
2. Confirm the login route and method in the running image: `docker compose exec app python -c "from app import app; print([(r.rule, sorted(r.methods)) for r in app.url_map.iter_rules() if 'auth/login' in r.rule])"`. It should show `/api/auth/login` with POST allowed. A GET to this path should return 405, not 404; if it returns 404, check the deployed image/route before interpreting any login test.
3. Sign in and exercise normal ticket, AI, comment, and audit-export workflows.
4. Send a small local request burst against a cheap endpoint. Confirm client-facing 429 responses have JSON content type and `Retry-After`; inspect Nginx logs. Keep tests local and low-volume.
5. Confirm only Nginx publishes a host port (host TCP port 8080 mapped to Nginx container port 80) and neither the app nor Redis publishes one. The current mapping listens on all host interfaces, so restrict access with the host firewall. Also check `docker ps --format "table {{.Names}}\\t{{.Ports}}"` for any old `secure-it-helpdesk` container; if it is no longer needed, stop it without deleting it so it cannot bypass Nginx on port 5000.
6. Check `docker compose exec redis redis-cli ping` (expected `PONG`) and `docker compose exec redis redis-cli dbsize` after hitting Flask endpoints (rate-limit counters should be present).
7. Test request-size handling using one local POST with a body of 6 MiB + 1 byte (expected HTTP 413), then test `client_header_timeout` / `client_body_timeout` using a small local-only slow-client test with a few sockets and a wait longer than 10 seconds. Close the test sockets immediately afterward.
8. Confirm a normal homepage request returns 200 after a short quiet period and that normal office workloads do not trigger limits too often. Tune limits using observed legitimate traffic.

No public-Internet DDoS simulation or runtime load test has been performed as part of these code changes.


## Non-root LAN deployment

The `compose.yaml` stack runs Nginx in front of Gunicorn, keeps the application and Redis ports private to the Compose network, and runs the Flask/Gunicorn container as UID/GID 10001 with Linux capabilities dropped and `no-new-privileges` enabled.

For a controlled LAN trial, set `NGINX_HTTP_PORT_MAPPING` to the server's reserved LAN IP and port 80, and configure the host firewall to allow only trusted LAN devices. Do not configure public router port forwarding.

Session cookies retain the `HttpOnly` and `SameSite=Lax` attributes. This HTTP-only configuration does not encrypt traffic in transit and should be limited to approved testing until an encrypted deployment is approved and implemented.

Existing named volumes created by older root-running images may need a one-time ownership repair before upgrading; preserve the database volume and never run `docker compose down -v` as part of this repair.
