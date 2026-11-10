# Controlled LAN deployment and non-root containers

> **Ubuntu/Linux:** follow the [Ubuntu Linux deployment guide](LINUX-DEPLOYMENT.md) for Docker Engine installation, setup, LAN access, checks, and troubleshooting. The PowerShell commands below are for a Windows Docker host.

The default compose.yaml publishes the helpdesk on **host port 8080** and forwards traffic to Nginx's internal port 80. It listens on the host's network interfaces so trusted LAN devices can connect using the computer's **current** LAN IPv4 address. No IP address is hardcoded in Compose.

**Transport warning:** this configuration uses HTTP only. Traffic between staff devices and the server is not encrypted. Do not use this setup for sensitive real employee data unless the organisation has explicitly approved this risk. Keep the service restricted to trusted LAN devices and never expose it through public router port forwarding.

## 1. Prepare the LAN environment

1. On the computer running Docker, run ipconfig in PowerShell and note the current IPv4 address under the active Wi-Fi or Ethernet adapter. You do not need to configure a static IP for this to work. If the address changes, check ipconfig again.
2. Copy the environment template and generate a secret:

   ~~~powershell
   Copy-Item deploy/production.env.example .env.production
   python -c "import secrets; print(secrets.token_urlsafe(64))"
   ~~~

3. Edit .env.production and set SECRET_KEY to the generated random value. The host-facing port is fixed at 8080 by compose.yaml; it is not configured in .env.production. If an older .env.production contains NGINX_HTTP_PORT_MAPPING, you can remove that obsolete line.
4. Configure the host firewall to allow inbound TCP port 8080 only from trusted LAN subnet(s). For example, in an elevated PowerShell window, replace the sample subnet below with your own trusted LAN subnet:

   ~~~powershell
   New-NetFirewallRule -DisplayName "Secure IT Helpdesk LAN" -Direction Inbound -Protocol TCP -LocalPort 8080 -RemoteAddress 192.168.1.0/24 -Action Allow -Profile Private
   ~~~

5. Keep .env.production untracked. The repository ignores .env.* environment files. Do not configure public router/NAT port forwarding.

## 2. Preserve the existing database volume

The Docker image runs as a non-root user. A named volume created by an older root-running image may contain root-owned SQLite files. If the app cannot write to its existing database after upgrading, repair the ownership once without deleting the volume:

~~~powershell
docker compose --env-file .env.production stop app nginx
docker compose --env-file .env.production build app
docker compose --env-file .env.production run --rm --no-deps --user 0:0 --cap-add CHOWN --entrypoint sh app -c "chown -R 10001:10001 /app/backend/instance"
~~~

The stop creates brief downtime so the old app cannot write while ownership is being changed. The one-off migration container adds only the CHOWN capability needed for the repair. This changes permissions in the existing helpdesk_instance volume; it does not remove the database or generated Flask secret key. **Do not run docker compose down -v.**

## 3. Start the stack

After configuring the secret and firewall, run:

~~~powershell
docker compose --env-file .env.production up --build -d
docker compose --env-file .env.production ps
docker compose --env-file .env.production port nginx 80
docker compose --env-file .env.production exec nginx nginx -t
docker compose --env-file .env.production exec app id
docker compose --env-file .env.production exec redis redis-cli ping
~~~

Expected checks:

- Nginx configuration test succeeds.
- The app reports UID/GID 10001, not root.
- Redis returns PONG.
- Only Nginx publishes a host port; Flask/Gunicorn port 5000 and Redis port 6379 are not published.
- The published port should show host port 8080 mapped to Nginx's container port 80.
- On the Docker host, open http://localhost:8080/. From another device on the same trusted LAN, open http://<current-host-LAN-IPv4>:8080/, replacing the placeholder with the current IPv4 address shown by ipconfig.

## 4. Validate application behavior

Run the security smoke test from a machine that can reach the configured service:

~~~powershell
python backend/test_security_controls.py --base-url http://<current-host-LAN-IPv4>:8080
~~~

Replace the placeholder with the Docker host's current LAN IPv4 address. This test checks the application response, browser security headers, CSRF token behavior, and HttpOnly/SameSite cookie attributes.

Then manually test Employee login, ticket submission with an attachment, IT Support ticket management, Administrator re-authentication, User Management, audit log viewing, and logout. Repeat these checks from a second trusted LAN device.

## Operational notes

- Gunicorn is the WSGI server used by the Docker image. Do not publish port 5000 or expose Gunicorn directly.
- The running app drops Linux capabilities and has no-new-privileges enabled. Only the persistent instance directory and generated AI model directory are intended to be writable by the non-root runtime user.
- The deployment is HTTP-only and does not encrypt application traffic or set the session cookie's Secure attribute. Keep it limited to controlled testing until an approved encrypted deployment is implemented.
- Docker publishes host port 8080 to Nginx's internal port 80. Use the host firewall to restrict access to the trusted LAN; Docker's port mapping alone is not an access-control rule.
- Back up the SQLite volume and generated secret securely. Never use docker compose down -v as a routine update command.
