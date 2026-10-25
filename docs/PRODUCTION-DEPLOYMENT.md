# Controlled LAN deployment and non-root containers

The default `compose.yaml` supports local development at `http://localhost:8080`. It can also be configured for a controlled office-LAN trial. This guide covers the network binding, non-root application container, and preserving the existing database volume.

**Transport warning:** this configuration uses HTTP only. Traffic between staff devices and the server is not encrypted. Do not use this setup for sensitive real employee data unless the organisation has explicitly approved this risk. The service must remain restricted to trusted LAN devices and must not be exposed through public router port forwarding.

## 1. Prepare the LAN environment

1. Give the server a fixed or DHCP-reserved LAN IPv4 address, for example `192.168.1.50`.
2. Copy the environment template and replace its sample address and secret:

   ```powershell
   Copy-Item deploy/production.env.example .env.production
   python -c "import secrets; print(secrets.token_urlsafe(64))"
   ```

3. Edit `.env.production`. Set `SECRET_KEY` to the generated random value and replace the sample IP with the server's actual LAN address:

   ```dotenv
   SECRET_KEY=REPLACE_WITH_A_LONG_RANDOM_SECRET_KEY
   NGINX_HTTP_PORT_MAPPING=192.168.1.50:80:80
   ```

4. Configure the host firewall to allow inbound TCP port 80 only from trusted office LAN subnet(s). Do not set up public router/NAT port forwarding.
5. Keep `.env.production` untracked. The repository ignores `.env.*` environment files.

## 2. Preserve the existing database volume

The Docker image runs as a non-root user. A named volume created by an older root-running image may contain root-owned SQLite files. If the app cannot write to its existing database after upgrading, repair the ownership once without deleting the volume:

```powershell
docker compose --env-file .env.production stop app nginx
docker compose --env-file .env.production build app
docker compose --env-file .env.production run --rm --no-deps --user 0:0 --cap-add CHOWN --entrypoint sh app -c "chown -R 10001:10001 /app/backend/instance"
```

The stop creates brief downtime so the old app cannot write while ownership is being changed. The one-off migration container adds only the `CHOWN` capability needed for the repair. This changes permissions in the existing `helpdesk_instance` volume; it does not remove the database or generated Flask secret key. **Do not run `docker compose down -v`.**

## 3. Start the stack

After the LAN IP, secret, and firewall have been configured:

```powershell
docker compose --env-file .env.production up --build -d
docker compose --env-file .env.production ps
docker compose --env-file .env.production exec nginx nginx -t
docker compose --env-file .env.production exec app id
docker compose --env-file .env.production exec redis redis-cli ping
```

Expected checks:

- Nginx configuration test succeeds.
- The app reports UID/GID 10001, not root.
- Redis returns `PONG`.
- Only Nginx publishes a host port; Flask/Gunicorn port 5000 and Redis port 6379 are not published.
- The service opens at `http://192.168.1.50` when using the example host mapping (replace the IP with the actual server address).

## 4. Validate application behavior

Run the security smoke test from a machine that can reach the configured service:

```powershell
python backend/test_security_controls.py --base-url http://192.168.1.50
```

Replace the address with the one configured in `.env.production`. This test checks the application response, browser security headers, CSRF token behavior, and HttpOnly/SameSite cookie attributes.

Then manually test Employee login, ticket submission with an attachment, IT Support ticket management, Administrator re-authentication, User Management, audit log viewing, and logout. Repeat these checks from a second trusted LAN device.

## Operational notes

- Gunicorn is the WSGI server used by the Docker image. Do not publish port 5000 or expose Gunicorn directly.
- The running app drops Linux capabilities and has `no-new-privileges` enabled. Only the persistent instance directory and generated AI model directory are intended to be writable by the non-root runtime user.
- The deployment is HTTP-only and does not encrypt application traffic or set the session cookie's `Secure` attribute. Keep it limited to controlled testing until an approved encrypted deployment is implemented.
- Back up the SQLite volume and generated secret securely. Never use `docker compose down -v` as a routine update command.
