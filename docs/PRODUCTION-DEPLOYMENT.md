# Production deployment: HTTPS, secure cookies, and non-root containers

The default `compose.yaml` remains a local-development stack at `http://localhost:8080`. For a server deployment, use the production override:

- Gunicorn serves Flask on the private Compose network; it is not published directly to the host.
- Nginx redirects HTTP to HTTPS and terminates TLS on port 443.
- Flask session cookies are marked `Secure; HttpOnly; SameSite=Lax`.
- The Flask/Gunicorn process runs as UID/GID `10001:10001`, drops Linux capabilities, and has `no-new-privileges` enabled.
- Redis and the application stay private to the Compose network. Only the Nginx ports are published.



## Deployment target: internal LAN

This setup is intended for staff devices on a private office LAN, not direct public-Internet access.

1. Give the host a **fixed or DHCP-reserved LAN IPv4 address** (example `192.168.1.50`).
2. Create an internal DNS record for a name such as `helpdesk.intranet.example.com` that resolves to that LAN address. Replace the example with a name managed by your organization. Prefer a name under a domain the organization controls; avoid relying on `.local`, which can conflict with multicast DNS.
3. Obtain a certificate whose subject alternative name matches that exact hostname. A certificate from the organization's internal CA is suitable when the CA root certificate is installed in the trusted root store on every staff device. Another option is a publicly trusted certificate for a domain the organization owns, using DNS-based validation while the service itself remains private.
4. Configure the host firewall to allow inbound TCP ports 80 and 443 **only from the trusted LAN subnet(s)**. Do not forward these ports from the Internet at the router. No public CDN/WAF is required solely for this private-LAN deployment; perimeter firewalling and network segmentation still matter.

Do not tell staff to browse by IP address unless the TLS certificate also includes that IP address as a subject alternative name. Use the internal DNS name so the URL and certificate match.

## 1. Prepare environment and certificates

Copy the template to a root-level file that is ignored by Git, then replace the sample LAN IP and secret with your actual values:

```powershell
Copy-Item deploy/production.env.example .env.production
python -c "import secrets; print(secrets.token_urlsafe(64))"
```

Edit `.env.production`: replace `SECRET_KEY` with the generated random value, and retain these port mappings for a normal public server:

```dotenv
NGINX_HTTP_PORT_MAPPING=192.168.1.50:80:80
NGINX_HTTPS_PORT_MAPPING=192.168.1.50:443:443
```

Obtain a valid TLS certificate for the domain from a trusted certificate authority (for example, Let's Encrypt). Do not use a self-signed certificate for a public service. Create the `certs` directory and place the certificate chain and private key at exactly:

- `certs/fullchain.pem`
- `certs/privkey.pem`

Edit `deploy/nginx-https.conf` and replace every occurrence of `YOUR_DOMAIN.example` with the exact domain included in the certificate. The HTTP server always redirects to that configured internal hostname. Port publishing is bound to the example LAN address by default; replace it with the actual fixed/reserved LAN address. Keep `certs/` and `.env.production` out of Git; these files are ignored by the repository.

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


## LAN-specific network verification

From a different staff device on the same trusted LAN, open `https://YOUR_DOMAIN.example` after replacing the placeholder with your internal DNS name. Confirm DNS resolves to the host's LAN IP, the browser reports a trusted certificate without warnings, and the HTTP URL redirects to HTTPS. Verify a device outside the permitted LAN cannot reach ports 80/443, and check that no router port forwarding exposes the service publicly.

The production config enables HSTS for one year. Enable that only after HTTPS and certificate renewal are working reliably on the selected internal hostname, because browsers remember the HTTPS-only policy for that host.
