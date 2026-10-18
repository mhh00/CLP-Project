# DoS / DDoS protection

## What this adds

This project now uses layered controls instead of relying on login lockouts alone:

- **Nginx reverse proxy:** request-rate zones for website traffic, API traffic, and login requests; a per-source concurrent-connection cap; bounded request sizes; and client/proxy timeouts to limit slow HTTP requests.
- **Flask-Limiter:** a sliding-window counter strategy, Redis-backed shared counters in the Docker deployment, broad per-IP defaults, and tighter limits for login, password changes, ticket creation, AI assessment, comments, and audit export.
- **Bounded application server:** Gunicorn worker/thread counts, a 30-second request timeout, request-header limits, keep-alive limit, and worker recycling.
- **Resource bounds:** Docker memory/CPU/PID limits for the app, proxy, and Redis. The app's existing 6 MiB Flask upload limit is retained. A root `.dockerignore` also keeps local secrets, SQLite databases, Python caches, and generated training exports out of the build context.
- **Safe client-IP handling:** the app only uses forwarded address information when `TRUSTED_PROXY_COUNT` is explicitly configured. Nginx overwrites `X-Forwarded-For` rather than trusting a client-supplied value.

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

Do not commit secrets. Keep the origin inaccessible directly from the Internet and terminate HTTPS at a trusted reverse proxy or DDoS-protection service.

## Important DDoS boundary

Per-IP controls work well for noisy clients and many HTTP floods, but attackers can distribute requests across a large number of source IPs. Application code and a single Nginx instance cannot absorb a volumetric attack that saturates your Internet connection or hosting provider.

For an Internet-facing deployment, put the origin behind a managed DDoS-protection/CDN/WAF service (for example Cloudflare), enable its network- and HTTP-layer DDoS protections, and prevent direct access to the origin. If that service sits in front of Nginx, configure Nginx's real-IP handling using only that provider's published/trusted proxy ranges and keep edge rate limits enabled. **Do not trust arbitrary `X-Forwarded-For` headers** or set `TRUSTED_PROXY_COUNT` to an arbitrary number; incorrect proxy trust lets clients spoof IP addresses and bypass per-IP controls.

The supplied Compose mapping binds Nginx to loopback on port 8080 by default, so it is suitable for local evaluation or as an origin behind a local TLS/edge proxy. It is not by itself a publicly reachable, TLS-enabled production deployment.

## Configuration notes

- Local `python app.py` development defaults to `memory://` rate-limit storage. This is intentionally for single-process development only; limits are reset on restart and are not shared across workers.
- The Compose stack uses Redis for shared rate counters. Redis is private to the Compose network, memory-bounded, and configured with `noeviction` so rate-limit counters are not silently discarded under memory pressure.
- If Redis is unavailable, requests depending on rate limiting fail rather than silently disabling the controls. Monitor Redis health and memory.
- Default limits are intentionally much higher than costly-operation limits to avoid penalizing a shared office/NAT address. Tune them against observed normal traffic before production.
- Running `python app.py` binds to `127.0.0.1` by default. `FLASK_HOST=0.0.0.0` is an explicit opt-in for development on a LAN, but it bypasses the Nginx layer and should not be used for public exposure. The Compose image uses Gunicorn behind Nginx.
- These controls are rate/resource safeguards, not a guarantee against all DoS/DDoS attacks.

## Safe verification

Run the application-level rate-limit smoke test in a development environment after installing the backend requirements:

```bash
cd backend
python test_dos_protection.py
```

The test sends only three requests to a temporary local test route and checks that excess requests receive a JSON HTTP 429 response. It does not simulate network traffic or test Nginx/edge capacity.

After starting Compose:

1. Check `docker compose ps` and confirm the app and Redis services are healthy.
2. Sign in and exercise normal ticket, AI, comment, and audit-export workflows.
3. Send a small local request burst against a cheap endpoint to observe HTTP 429 responses and Nginx logs. Keep tests local and low-volume; do not generate traffic against public systems.
4. Confirm `http://localhost:5000` and Redis port 6379 are **not** published by Compose.
5. Check that legitimate office workloads do not trigger limits too often, then adjust zones and Flask limits if needed.

No public-Internet DDoS simulation or runtime load test has been performed as part of these code changes.
