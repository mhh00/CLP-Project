# Windows deployment with Docker Desktop (controlled LAN)

This guide explains how to deploy the Secure AI-Assisted IT Helpdesk on a Windows computer using Docker Desktop, Docker Compose v2 and Windows Defender Firewall. It also documents the client-IP attribution limitation that can occur with Docker Desktop and additional reverse proxies.

> **Security warning:** The repository's default deployment uses HTTP only. Browser traffic is not encrypted. Use it only for a controlled LAN trial with test or otherwise approved data. Do not expose port 8080 through public router port forwarding.

## 1. Install the required software

Install:

- [Git for Windows](https://git-scm.com/download/win)
- [Docker Desktop for Windows](https://docs.docker.com/desktop/setup/install/windows-install/)

Start Docker Desktop and wait until the Docker Engine reports that it is running. The application image is Linux-based, so Docker Desktop must be using Linux containers.

Open PowerShell and verify the tools:

~~~powershell
git --version
docker --version
docker compose version
docker info --format "{{.OSType}}"
~~~

The last command should return linux. If Docker Desktop is in Windows-container mode, switch it to Linux containers before continuing.

## 2. Clone the repository

Choose a folder for the project. For example:

~~~powershell
New-Item -ItemType Directory -Force "$HOME\projects" | Out-Null
Set-Location "$HOME\projects"
git clone https://github.com/mhh00/CLP-Project.git
Set-Location .\CLP-Project
git switch main
~~~

If you already cloned the repository, open PowerShell in that existing project folder. Check for local changes before updating:

~~~powershell
git status --short
~~~

Do not discard local changes. Save or commit work you need to keep, then update the deployment branch:

~~~powershell
git switch main
git pull --ff-only origin main
~~~

Run all Docker Compose commands from the project root, where compose.yaml is located.

## 3. Configure the deployment secret

The application can generate its own persistent Flask secret key, so an environment file is not strictly required. For this Windows deployment guide, an explicit .env.production file is used so the deployment secret is easy to manage and back up.

Copy the example file and generate a strong random value:

~~~powershell
Copy-Item deploy/production.env.example .env.production
python -c "import secrets; print(secrets.token_urlsafe(64))"
~~~

Copy the generated value. Open the environment file:

~~~powershell
notepad .env.production
~~~

Replace the placeholder after SECRET_KEY= with the generated value. Save and close Notepad. Do not add quotation marks around the value.

Docker Compose does not automatically load a file named .env.production. Therefore, **include --env-file .env.production after docker compose in every Compose command** used for this deployment.

The repository's .gitignore excludes .env.* files. Do not commit .env.production or share its contents. Keep a secure copy for backups; changing the secret can invalidate existing sessions.

### Alternative: let the application generate the key

If you do not want to provide an explicit SECRET_KEY, you can skip the .env.production file and omit --env-file .env.production from the commands. When no SECRET_KEY environment value is supplied, Flask generates a random key and stores it in /app/backend/instance/secret_key inside the persistent helpdesk_instance volume. It reuses that saved key on later starts.

Do not switch between an explicit environment key and an automatically generated key without planning the change and preserving the key currently in use.

## 4. Find the Windows computer's LAN IP address

On the Windows computer running Docker Desktop, open PowerShell and run:

~~~powershell
ipconfig
~~~

Find the active Wi-Fi or Ethernet adapter and note its IPv4 Address. Do not use:

- 127.0.0.1, which is loopback and only refers to the same computer.
- A Docker or WSL virtual-network address.
- The internal IP address of an application container.

You do not need a static IP for a short LAN trial. If DHCP changes the computer's address, run ipconfig again and use the new IPv4 address. For a longer deployment, ask the network administrator for a DHCP reservation or internal DNS name.

## 5. Restrict Windows Firewall access [If Needed]

The Compose file publishes host TCP port 8080 and listens on the host's network interfaces. Restrict inbound access to the trusted LAN subnet.

First, check the network profile:

~~~powershell
Get-NetConnectionProfile
~~~

Use a Private profile only for a network you trust and administer. In an elevated PowerShell window, replace the example subnet with the actual trusted LAN subnet:

~~~powershell
New-NetFirewallRule -DisplayName "Secure IT Helpdesk LAN" -Direction Inbound -Protocol TCP -LocalPort 8080 -RemoteAddress 192.168.1.0/24 -Action Allow -Profile Private
~~~

Do not use the sample subnet without checking your own network. Do not create a public-profile allow rule and do not configure public router/NAT port forwarding.

Docker Desktop routes Linux-container networking through its Windows backend. If the firewall still blocks a connection, review the Windows Defender Firewall rules and Docker Desktop networking guidance. See [Docker Desktop networking](https://docs.docker.com/desktop/features/networking/).

## 6. Build and start the helpdesk

From the project root, run:

~~~powershell
docker compose --env-file .env.production up --build -d
~~~

The first build may take several minutes. It installs the Python dependencies, including scikit-learn, and trains the ticket-severity model as part of the image build.

### What happens on the first startup

When you run docker compose --env-file .env.production up --build -d:

1. Compose creates the named helpdesk_instance volume if it does not exist.
2. The volume-init service prepares the persistent instance directory and sets its ownership and permissions for the non-root application user.
3. The generated-data-init service creates backend/ai/data/generated on the Windows host and prepares it for the non-root application user.
4. The application uses the SECRET_KEY from .env.production. If no SECRET_KEY is supplied, Flask generates a random key and saves it in the persistent instance directory.
5. The database initialization process creates the SQLite database, required tables, roles and permissions if they do not already exist.
6. **If the database contains no users, the initialization process creates the default Administrator account: username admin, password admin.**
7. The database migration script applies the supported schema updates before Gunicorn starts. Nginx starts after the application reports healthy.

The default admin account is only created when the database contains no users. Existing users and tickets are preserved. An existing automatically generated secret key is reused. **Log in with admin / admin on a fresh database and change the password immediately.**

The SQLite database and automatically generated secret key are stored in the helpdesk_instance volume. AI feedback and generated training exports are stored separately in backend/ai/data/generated on the Windows host. Back up both locations. If you use .env.production, back up that file securely as well.

### Check the containers

~~~powershell
docker compose --env-file .env.production ps -a
docker compose --env-file .env.production logs --tail=200 app
docker compose --env-file .env.production logs --tail=200 nginx
~~~

The app and nginx services should be running, and the app should report healthy. The volume-init and generated-data-init services are one-shot setup services; an Exited (0) status is expected after they finish successfully.

### Open the application

On the Windows Docker host, open:

http://localhost:8080

From another computer on the same trusted LAN, open the Windows computer's current IPv4 address from ipconfig:

~~~text
http://WINDOWS_LAN_IP:8080
~~~

For example, if the active Windows adapter has IPv4 address 192.168.1.100, open http://192.168.1.100:8080 on the other computer.

You can test the port from another Windows device using:

~~~powershell
Test-NetConnection -ComputerName 192.168.1.100 -Port 8080
~~~

Replace the sample address with the Docker host's current LAN IPv4 address. A successful TCP test confirms that the port is reachable; it does **not** confirm that the application can identify the original client IP address. That is a separate issue explained below.

### Change the host port (optional)

The default Compose configuration publishes host port **8080** to Nginx's internal container port **80**. The mapping format is:

~~~yaml
ports:
  - "HOST_PORT:CONTAINER_PORT"
~~~

For example, to use host port 8090, edit the Nginx service in the root compose.yaml file:

~~~yaml
nginx:
  ports:
    - "8090:80"
~~~

Change only the number before the colon. Keep the container port at 80. Do not change the Flask/Gunicorn port 5000 or Redis port 6379; they are internal services and are not published to the Windows host.

Save compose.yaml. From the project root, apply the new mapping:

~~~powershell
docker compose --env-file .env.production up -d nginx
docker compose --env-file .env.production ps
docker compose --env-file .env.production port nginx 80
~~~

The port command should show host port 8090 mapped to Nginx's container port 80. Open the application using:

- On the Windows Docker host: http://localhost:8090
- From another LAN device: http://WINDOWS_LAN_IP:8090

Replace WINDOWS_LAN_IP with the current IPv4 address of the active Wi-Fi or Ethernet adapter shown by ipconfig.

#### Update Windows Defender Firewall

If you previously created the firewall rule from Section 5 for port 8080, remove that old rule and create a rule for the new host port. Run PowerShell as Administrator. The following commands assume the old rule has the exact display name shown in Section 5:

~~~powershell
Get-NetFirewallRule -DisplayName "Secure IT Helpdesk LAN" -ErrorAction SilentlyContinue | Remove-NetFirewallRule

New-NetFirewallRule -DisplayName "Secure IT Helpdesk LAN - TCP 8090" -Direction Inbound -Protocol TCP -LocalPort 8090 -RemoteAddress 192.168.1.0/24 -Action Allow -Profile Private
~~~

Replace 192.168.1.0/24 with the trusted LAN subnet used by your network. If you used a different firewall rule name, inspect and update that rule separately. Do not leave an old broad allow rule for port 8080 unless it is still needed for another service.

From another LAN computer, test the new port:

~~~powershell
Test-NetConnection -ComputerName 192.168.1.100 -Port 8090
~~~

Replace the sample IP address with the Windows Docker host's current LAN IPv4 address. A successful TCP test confirms port reachability; it does not confirm that Nginx receives the original client IP address. See Section 8 for the client-IP limitation.

#### Update test URLs

Use the new port when running application tests against the local stack:

~~~powershell
python backend/test_security_controls.py --base-url http://127.0.0.1:8090
~~~

For tests from another computer, use the Windows host's LAN address instead of 127.0.0.1. The README examples, CI workflow and some local test examples use the default port 8080. If you permanently change the default port in a shared repository revision, update those references as well. For a machine-specific change, record the custom port so it can be retained during future updates.

## 7. Validate the application

Check the Nginx configuration:

~~~powershell
docker compose --env-file .env.production exec nginx nginx -t
~~~

Check Redis:

~~~powershell
docker compose --env-file .env.production exec redis redis-cli ping
~~~

Expected output:

~~~text
PONG
~~~

Confirm the Flask application runs as the non-root account:

~~~powershell
docker compose --env-file .env.production exec app id
~~~

The application process should show UID and GID 10001.

Run the application security smoke test from the project root on a machine that can reach the service:

~~~powershell
python backend/test_security_controls.py --base-url http://127.0.0.1:8080
~~~

For a test from another device, replace 127.0.0.1 with the Windows host's LAN IPv4 address.

Manually test Employee login, ticket submission with an attachment, IT Support ticket management, Administrator reauthentication, User Management, audit log viewing and logout. Repeat the browser checks from a second trusted LAN device.

## 8. Windows Docker Desktop: client IP attribution and lockout behavior

**Reaching the application and identifying the original client are two different things.** A browser may successfully open http://WINDOWS_LAN_IP:8080 while the application records a Docker gateway or proxy address instead of the actual computer that made the request.

### Why this can happen

Docker Desktop runs Linux containers inside a lightweight Linux virtual machine. Its Windows networking backend forwards connections between Windows, the VM and the containers. Depending on the network path, Docker Desktop, NAT, port forwarding or another reverse proxy may become the address visible to the Nginx container. See the official [Docker Desktop networking overview](https://docs.docker.com/desktop/features/networking/).

The current repository configuration has one Nginx reverse proxy in front of Flask:

- Compose sets TRUSTED_PROXY_COUNT to 1.
- Flask uses ProxyFix to read the forwarded client address from that trusted proxy.
- Nginx sets X-Real-IP and X-Forwarded-For to its own $remote_addr value. It deliberately overwrites incoming forwarding headers instead of trusting values supplied by a client.

This is a security measure against forged forwarding headers. However, it also means Flask can only receive the address that Nginx itself sees. If Docker Desktop or an upstream proxy has already replaced the original client address, Flask cannot recover it from the request.

During Windows Docker Desktop testing, addresses such as 172.18.0.1 and 127.0.0.1 were observed instead of the remote device's LAN address:

- 172.18.0.1 may be a Docker network gateway or proxy address in that particular network layout.
- 127.0.0.1 is a loopback address. It indicates that the request reached Nginx through a local/loopback path, not that the remote device itself has that address.

These are examples from the tested environment, not fixed addresses that every Windows installation will use. The exact point where the original address is translated depends on the Docker Desktop version, WSL 2/networking path, port forwarding and reverse-proxy topology.

### Why this affects security controls

The Nginx rate-limit zones are keyed by the address Nginx sees. The application also uses the request's client address for IP-related security and audit behavior. If different users arrive with the same gateway/proxy address:

- Nginx may apply a shared rate limit to several users.
- Login failures from different devices may be grouped under one address.
- IP-based lockout behavior may affect other users behind the same gateway.
- Audit logs may record the proxy/gateway rather than the actual employee device.

Changing the URL to use the Windows LAN address, changing the host port, or checking ipconfig does not fix address translation inside the Docker networking path.

### How to identify the problem

1. Open the application from a second device on the LAN, not only from the Windows Docker host.
2. Make a request or attempt a login from that second device.
3. Inspect the Nginx access logs:

   ~~~powershell
   docker compose --env-file .env.production logs --tail=200 nginx
   ~~~

4. Check the client address recorded in the application's audit logs.
5. Repeat from another device with a different LAN IP address.

If Nginx logs show the same gateway/proxy address for different clients, the original address has already been lost before Flask receives the request.

### If Nginx Proxy Manager or another reverse proxy is also used

The repository's Compose stack already includes Nginx. Placing Nginx Proxy Manager or another reverse proxy in front of it adds another proxy hop.

With the current configuration, the repository's Nginx forwards its own $remote_addr to Flask and overwrites the earlier X-Forwarded-For value. If the connection to it comes from Nginx Proxy Manager, the application may therefore see the NPM container or Docker gateway address rather than the original client.

Do not solve this by blindly increasing TRUSTED_PROXY_COUNT or accepting arbitrary X-Forwarded-For headers. The proxy chain must be deliberately configured so that only known, trusted proxies can supply forwarding information, and direct access to the backend must remain blocked. The current Compose configuration is designed for its included Nginx proxy, not an unconfigured additional proxy in front of it.

### Recommended testing environment

Use native Docker Engine on the intended Ubuntu/Linux host for final client-IP attribution, rate-limit and account-lockout testing. Confirm that separate LAN clients are recorded as separate addresses before relying on IP-based security controls.

Windows Docker Desktop remains useful for development and general application testing, but do not assume its client-IP behavior is identical to native Linux Docker. If Windows Docker Desktop must be used for an operational deployment, document the exact proxy/network topology and verify the original address is preserved end to end before enabling reliance on per-client IP controls.

## 9. Safely update the Windows deployment

Back up the database, generated AI feedback, secret key and environment file before updating. Follow [BACKUP-RESTORE.md](BACKUP-RESTORE.md).

From the repository root:

~~~powershell
git status --short
git switch main
git pull --ff-only origin main
docker compose --env-file .env.production up --build -d
docker compose --env-file .env.production ps -a
docker compose --env-file .env.production logs --tail=200 app nginx
~~~

If git status reports local changes, save or commit anything you need before pulling. Do not discard local changes just to complete an update.

The application runs database initialization and migration scripts when the app container starts. A newer version may change the database schema. A code rollback does not automatically reverse database migrations; use the rollback instructions in [BACKUP-RESTORE.md](BACKUP-RESTORE.md).

## 10. Troubleshooting

### The application opens on localhost but not from another device

1. Run ipconfig on the Windows host and confirm the active Wi-Fi/Ethernet IPv4 address.
2. From the second device, use http://WINDOWS_LAN_IP:8080, not localhost or a Docker container IP.
3. Check Windows Defender Firewall and confirm the inbound TCP 8080 rule applies to the correct trusted LAN subnet and Private network profile.
4. Check that Docker Desktop is running Linux containers and that the Compose stack is healthy.
5. Test the port from the other device with Test-NetConnection.
6. Do not configure public router/NAT port forwarding.

### The app cannot write to the database or AI feedback directory

The Compose file includes one-shot permission-preparation services. Run them again without deleting data:

~~~powershell
docker compose --env-file .env.production run --rm --no-deps volume-init
docker compose --env-file .env.production run --rm --no-deps generated-data-init
docker compose --env-file .env.production up -d
~~~

These services repair ownership and permissions for the named instance volume and the generated AI feedback directory. Do not delete the volume to solve a permission problem.

### The app does not become healthy

Collect the following output:

~~~powershell
docker compose --env-file .env.production ps -a
docker compose --env-file .env.production logs --tail=200 app
docker compose --env-file .env.production logs --tail=200 nginx
docker compose --env-file .env.production logs --tail=100 redis
~~~

Check that the Docker image built successfully, Docker Desktop has enough disk space and memory, Redis becomes healthy, and the app becomes healthy before Nginx starts.

### The audit logs show 172.18.0.1, 127.0.0.1 or one shared address

Follow Section 8. Do not assume the address is the user's actual LAN IP. Confirm the Nginx access log and the proxy chain, and perform final IP-based security testing on native Linux.

For database backups, restoration, moving the system to a new machine and rollback, follow [BACKUP-RESTORE.md](BACKUP-RESTORE.md).

## Useful commands

Run these from the project root. Include --env-file .env.production after docker compose when using the explicit Windows environment file.

| Command | Purpose |
|---|---|
| docker compose ps -a | Show service status and health |
| docker compose logs -f app | Follow application logs |
| docker compose logs --tail=200 nginx | View recent Nginx logs |
| docker compose up -d | Start the existing stack |
| docker compose up --build -d | Rebuild and start/update the stack |
| docker compose stop | Stop containers without removing them |
| docker compose start | Start stopped containers |
| docker compose down | Stop and remove containers and network, keeping the database volume |

**Do not run docker compose down -v unless you intentionally want to delete the database volume.** It deletes the SQLite database and the generated secret key stored in the volume. AI feedback is stored separately in backend/ai/data/generated and must be preserved separately.
