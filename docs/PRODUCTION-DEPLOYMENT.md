# Production deployment: HTTPS, secure cookies, and non-root containers

The default `compose.yaml` remains a local-development stack at `http://localhost:8080`. For a server deployment, use the production override:

- Gunicorn serves Flask on the private Compose network; it is not published directly to the host.
- Nginx redirects HTTP to HTTPS and terminates TLS on port 443.
- Flask session cookies are marked `Secure; HttpOnly; SameSite=Lax`.
- The Flask/Gunicorn process runs as UID/GID `10001:10001`, drops Linux capabilities, and has `no-new-privileges` enabled.
- Redis and the application stay private to the Compose network. Only the Nginx ports are published.

## 1. Prepare environment and certificates

Copy the template to a root-level file that is ignored by Git:

```powershell
Copy-Item deploy/production.env.example .env.production
python -c "import secrets; print(secrets.token_urlsafe(64))"
```

Edit `.env.production`: replace `SECRET_KEY` with the generated random value, and retain these port mappings for a normal public server:

```dotenv
NGINX_HTTP_PORT_MAPPING=80:80
NGINX_HTTPS_PORT_MAPPING=443:443
```

Obtain a valid TLS certificate for the domain from a trusted certificate authority (for example, Let's Encrypt). Do not use a self-signed certificate for a public service. Create the `certs` directory and place the certificate chain and private key at exactly:

- `certs/fullchain.pem`
- `certs/privkey.pem`

Edit `deploy/nginx-https.conf` and replace every occurrence of `YOUR_DOMAIN.example` with the exact domain included in the certificate. The HTTP server always redirects to that configured domain. Keep `certs/` and `.env.production` out of Git; these files are ignored by the repository.

Certificate issuance and renewal are intentionally managed outside this Compose file. After renewing the certificate files, recreate/reload Nginx so it loads the renewed certificate. Keep the private key readable by the Nginx container but inaccessible to unrelated host users.

## 2. Preserve the existing database volume

The new image uses a non-root user. A named Docker volume created by the older root-running image may still have root-owned SQLite files. Repair ownership once **without deleting the volume**:

```powershell
docker compose --env-file .env.production -f compose.yaml -f compose.production.yaml stop app nginx
docker compose --env-file .env.production -f compose.yaml -f compose.production.yaml build app
docker compose --env-file .env.production -f compose.yaml -f compose.production.yaml run --rm --no-deps --user 0:0 --cap-add CHOWN --entrypoint sh app -c "chown -R 10001:10001 /app/backend/instance"
```

The stop creates brief downtime but prevents the old app from writing while ownership is being changed. The one-off migration container adds only the `CHOWN` capability needed for the ownership repair; the running app remains capability-restricted. This changes permissions of the existing `helpdesk_instance` volume; it does not remove the database or generated Flask secret key. Never run `docker compose down -v` to perform this upgrade.

## 3. Start the HTTPS deployment

After the domain and certificate files are ready:

```powershell
docker compose --env-file .env.production -f compose.yaml -f compose.production.yaml up --build -d
docker compose --env-file .env.production -f compose.yaml -f compose.production.yaml ps
docker compose --env-file .env.production -f compose.yaml -f compose.production.yaml exec nginx nginx -t
docker compose --env-file .env.production -f compose.yaml -f compose.production.yaml exec app id
docker compose --env-file .env.production -f compose.yaml -f compose.production.yaml exec redis redis-cli ping
```

Expected checks:

- Nginx configuration test succeeds.
- The app reports UID/GID 10001, not root.
- Redis returns `PONG`.
- Only Nginx publishes ports 80 and 443; the Flask port 5000 and Redis port 6379 are not published to the host.
- `http://YOUR_DOMAIN.example` redirects to HTTPS.
- The HTTPS page opens with a certificate trusted for the configured domain.

The app container still runs Gunicorn as the WSGI server using bounded workers, threads, request limits, timeouts, and worker recycling. The development server in `python app.py` is not used by the Docker image.

## 4. Verify cookie flags and application behavior

Run the security smoke tests against the **browser-facing HTTPS URL**, not an internal container URL:

```powershell
python backend/test_security_controls.py --base-url https://YOUR_DOMAIN.example
```

The smoke test now verifies that the session cookie is `HttpOnly`, uses `SameSite=Lax`, and has the `Secure` attribute when the supplied URL is HTTPS. A local HTTP run expects Secure to be absent so local development sessions continue to work.

Finally, manually test Employee login, ticket submission with an attachment, IT Support ticket management, Administrator re-authentication, User Management, audit log viewing, and logout. After certificate renewal, verify HTTPS still works.

## Operational notes

- The production override sets `SESSION_COOKIE_SECURE=true`; do not disable it for an HTTPS deployment. If it is enabled while testing directly over plain HTTP, browsers will not send the session cookie over that HTTP connection.
- HTTPS certificates must match the configured hostname and be renewed before expiry. This repository does not provision certificates or automatically renew them.
- Run the production app behind Nginx/HTTPS. Do not publish port 5000 or expose Gunicorn directly to the Internet.
- The image trains and ships the AI model at build time. The only application directories intentionally made writable to the non-root runtime user are the persistent instance directory and the generated AI model directory.
- The container has a non-root user and reduced Linux capabilities, but the Docker host, certificate management, backups, and server firewall still need normal operational protection.
