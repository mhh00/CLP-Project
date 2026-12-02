# Ubuntu Linux deployment (HTTP-only)

This guide explains how to install and deploy the Secure AI-Assisted IT Helpdesk on a fresh Ubuntu machine or VirtualBox VM using Docker Engine and Docker Compose. It uses the repository's standard compose.yaml. TLS is not configured.

> **Important:** This is an HTTP-only controlled-LAN deployment. Browser traffic is not encrypted. Do not use real employee credentials, confidential ticket details or sensitive attachments unless the organisation has explicitly accepted this risk and approved the deployment. Do not expose port 8080 through public router port forwarding.

## 1. Install Git, Docker Engine and Compose

Open a terminal on the Ubuntu machine. Update the package list and install Git, Docker Engine and the Compose v2 plugin:

~~~bash
sudo apt update
sudo apt install -y git docker.io docker-compose-v2
sudo systemctl enable --now docker
~~~

Check that the tools are installed and the Docker service is running:

~~~bash
git --version
docker --version
docker compose version
sudo systemctl status docker --no-pager
~~~

If Ubuntu cannot find docker-compose-v2, use Docker's official Ubuntu apt repository and install Docker CE with the Compose plugin. Follow the current [official Docker Engine installation instructions for Ubuntu](https://docs.docker.com/engine/install/ubuntu/). The packages from that repository are docker-ce, docker-ce-cli, containerd.io, docker-buildx-plugin and docker-compose-plugin.

### Run Docker without sudo (optional)

To allow your Linux user to run Docker commands without prefixing them with sudo:

~~~bash
sudo usermod -aG docker "$USER"
newgrp docker
docker ps
~~~

If docker ps still reports a socket permission error, log out of Ubuntu and sign back in, then check:

~~~bash
groups
docker ps
~~~

The output of groups should include docker. Adding a user to the docker group grants root-level privileges on the machine. If you do not want that, keep using sudo for Docker commands instead.

## 2. Clone the repository

Choose a folder in which you want to keep the project. The following example uses a projects folder under your home directory:

~~~bash
mkdir -p ~/projects
cd ~/projects
git clone https://github.com/mhh00/CLP-Project.git
cd CLP-Project
git switch main
~~~

If you have already cloned the repository, open a terminal in the existing project folder instead. Before updating or switching branches, check whether you have local changes:

~~~bash
git status --short
~~~

Do not discard local changes. Save or commit work you need to keep, then update the deployment branch:

~~~bash
git switch main
git pull --ff-only origin main
~~~

All Docker Compose commands in this guide must be run from the project root, where compose.yaml is located.

## 3. Check the Ubuntu system clock

The application stores timestamps in UTC and formats user-facing dates and times in Bahrain time (UTC+03:00). Check that the Ubuntu VM's system clock is synchronized:

~~~bash
timedatectl status
date
date -u
~~~

For Bahrain-local time in the Ubuntu terminal and system logs, set the host timezone and enable network time synchronization:

~~~bash
sudo timedatectl set-timezone Asia/Bahrain
sudo timedatectl set-ntp true
timedatectl status
~~~

Confirm that the timezone is Asia/Bahrain and that the system clock is synchronized. Docker containers share the host's system clock, so an incorrect VM clock would affect recorded timestamps even though application display formatting is timezone-aware. The application's Bahrain display formatting does not depend on the Ubuntu host timezone setting.

## 4. Configure the Flask secret key

**You do not have to create a secret key manually for the standard deployment.** When compose.yaml does not receive a SECRET_KEY environment value, the Flask application generates a random secret key during its first startup and saves it in:

~~~text
/app/backend/instance/secret_key
~~~

That file is stored inside the persistent helpdesk_instance Docker volume. It is reused after container restarts and ordinary updates. The volume-init service prepares the directory permissions so the non-root application can write the file.

### Optional: provide your own secret through .env

An administrator may instead provide an explicit secret key in a root-level .env file. This file is read automatically by Docker Compose:

~~~bash
if [ ! -f .env ]; then
    umask 077
    printf 'SECRET_KEY=%s\n' "$(python3 -c 'import secrets; print(secrets.token_urlsafe(64))')" > .env
    chmod 600 .env
    echo "Created .env with a new secret key."
else
    echo ".env already exists; keeping the existing file."
fi
~~~

The .gitignore file excludes .env and .env.*. Never commit the file or share its contents. If you use an explicit environment secret, keep the same value for future starts and include the file in secure backups. Changing it can invalidate existing user sessions.

If you do not create .env or set SECRET_KEY another way, the application generates and persists its own secret key in the Docker volume as described above. Do not manually delete or replace that key.

## 5. Build and start the helpdesk

From the project root, run:

~~~bash
docker compose up --build -d
~~~

The first build may take several minutes. The Dockerfile installs the Python dependencies, including scikit-learn, and trains the ticket-severity model as part of the image build.

### What the startup command does on a fresh deployment

When you run docker compose up --build -d:

1. Docker Compose creates the named helpdesk_instance volume if it does not exist.
2. The volume-init service prepares the persistent instance directory and sets its ownership and permissions for the non-root application user.
3. The generated-data-init service creates backend/ai/data/generated on the Ubuntu host and prepares it for the non-root application user.
4. The app checks for a supplied SECRET_KEY. If one is not supplied and no saved secret exists, Flask generates a random secret key and saves it in the persistent instance directory.
5. The database initialization process creates the SQLite database, required tables, roles and permissions if they do not already exist.
6. **If the database contains no users, the initialization process creates the default Administrator account: username admin, password admin.**
7. The database migration script applies the supported schema updates before Gunicorn starts. Nginx starts after the application reports healthy.

The default admin account is created only when the database contains no users. Existing users, tickets and other database records are not replaced. An existing generated secret key is reused. **Log in with admin / admin on a fresh database and change the password immediately.**

The database and automatically generated secret key are kept in the helpdesk_instance named volume. AI feedback and generated training exports are stored separately in backend/ai/data/generated on the host. Both locations must be preserved when backing up or moving the deployment.

### Check that the services started

~~~bash
docker compose ps -a
~~~

The app and nginx services should be running, and the app should report healthy. The volume-init and generated-data-init services are one-shot setup services; an Exited (0) status is expected after they finish successfully.

Follow the application logs:

~~~bash
docker compose logs -f app
~~~

Press Ctrl+C to stop watching the logs; this does not stop the containers.

If the application does not become healthy, inspect the logs:

~~~bash
docker compose logs --tail=200 app
docker compose logs --tail=200 nginx
docker compose ps -a
~~~

## 6. Open the helpdesk on the network

### From the Ubuntu machine

Open this address in a browser on the Ubuntu machine:

http://localhost:8080

You can also test the response from the terminal:

~~~bash
curl -I http://127.0.0.1:8080/
~~~

### From another computer on the LAN

Find the VM's IP addresses:

~~~bash
hostname -I
~~~

Use the Ubuntu VM's LAN IPv4 address (usually an address on the same subnet as the other computers), not a Docker bridge address. On another device, open:

~~~text
http://VM_LAN_IP:8080
~~~

For example, if the VM's LAN address is 192.168.1.150, use http://192.168.1.150:8080.

The VM's DHCP address can change. For a short test, use its current address. For a longer LAN trial, arrange a DHCP reservation or an internal DNS record with the network administrator. A static public IP is not required for access within the LAN.

### VirtualBox network mode

VirtualBox normally starts VMs with NAT networking.

- **Bridged Adapter:** usually the simplest option when other devices on the LAN need to reach the VM. The VM receives its own LAN address through DHCP. Find the current address with hostname -I.
- **NAT:** the VM can usually reach the Internet, but other devices cannot normally connect directly to the VM's private NAT address. A VirtualBox port-forwarding rule can make port 8080 reachable from the host computer. For access from other LAN devices, use Bridged networking or a network design that routes traffic to the VM.

### Firewall warning

Check whether UFW is enabled:

~~~bash
sudo ufw status verbose
~~~

**Do not rely on a normal ufw allow rule alone to restrict Docker's published port 8080.** Docker's port-publishing rules can divert forwarded traffic before it reaches the UFW rules. Restricting access to a trusted LAN subnet requires an appropriate rule in Docker's forwarding firewall path (for example, the DOCKER-USER chain when using Docker's iptables backend), or another firewall configuration tested with Docker. See Docker's [packet-filtering and firewall documentation](https://docs.docker.com/engine/network/packet-filtering-firewalls/) before exposing the service to other devices.

Until the firewall restriction has been configured and tested, keep the VM on a trusted private network and do not configure public Internet port forwarding.

### Change the host port (optional)

The default Compose configuration publishes host port **8080** to Nginx's internal container port **80**. The mapping format is:

~~~yaml
ports:
  - "HOST_PORT:CONTAINER_PORT"
~~~

For example, to make users open the helpdesk on port 8090 instead of 8080, edit the Nginx service in the root compose.yaml file:

~~~yaml
nginx:
  ports:
    - "8090:80"
~~~

Change only the number before the colon. Keep the container port at 80. Do not change the Flask/Gunicorn port 5000 or the Redis port 6379; they are internal services and are not published to the host.

Save compose.yaml, then apply the new mapping from the project root:

~~~bash
docker compose up -d nginx
docker compose ps
docker compose port nginx 80
~~~

The port command should show the host mapping using 8090. Open the application using:

- On the Ubuntu machine: http://localhost:8090
- From another LAN device: http://VM_LAN_IP:8090

Replace VM_LAN_IP with the Ubuntu machine's current LAN IPv4 address. Update any firewall rule that was restricted to port 8080 so that it allows the new host port from trusted LAN devices. Docker-published ports can bypass ordinary UFW filtering, so validate the actual access restriction using the Docker forwarding firewall path described in the Firewall warning above.

If you run the security smoke test, use the new port in its base URL:

~~~bash
python3 backend/test_security_controls.py --base-url http://127.0.0.1:8090
~~~

The repository's README examples, CI workflow and some local test examples use the default port 8080. If you permanently change the default port in a shared repository revision, update those references as well. For a machine-specific change, keep a note of the custom port so future updates do not accidentally restore the default mapping.

## 7. Log in and create test accounts

On a fresh database, use the initial Administrator account:

- Username: admin
- Password: admin

Change the password immediately after the first login. Do not leave the default credentials active when another person can reach the application.

To create the sample Employee and IT Support accounts, run:

~~~bash
docker compose exec app python seed_users.py
~~~

The script prompts for a password and confirmation for each account it needs to create. It skips accounts that already exist, including the Administrator account created during database initialization.

Use strong, unique passwords for all accounts. These are sample accounts for testing, not accounts to share between staff.

## 8. Run the security checks

Run the Nginx configuration test:

~~~bash
docker compose exec nginx nginx -t
~~~

Check Redis:

~~~bash
docker compose exec redis redis-cli ping
~~~

Expected output:

~~~text
PONG
~~~

Confirm that the Flask application runs as the non-root account:

~~~bash
docker compose exec app id
~~~

The application process should show UID and GID 10001.

Run the application security smoke test from the project root on a machine with the test's Python dependencies installed:

~~~bash
python3 backend/test_security_controls.py --base-url http://127.0.0.1:8080
~~~

If running the test from another machine, replace 127.0.0.1 with the VM's reachable LAN address.

Also test the main application workflow manually: Employee login, ticket submission and attachment upload, IT Support ticket management, Administrator reauthentication, User Management, audit logs and logout. Repeat the browser checks from another trusted LAN device.

## 9. Safely update the deployment

Back up the database, generated AI feedback, secret key and environment file before updating. Follow [BACKUP-RESTORE.md](BACKUP-RESTORE.md).

From the project root:

~~~bash
git status --short
git switch main
git pull --ff-only origin main
docker compose up --build -d
docker compose ps -a
docker compose logs --tail=200 app nginx
~~~

If git status reports local changes, save or commit anything you need before pulling. Do not discard local changes just to complete an update.

The application runs its database initialization and migration scripts when the app container starts. A new version may change the database schema; do not assume that checking out older application code will automatically reverse a migration. Use the rollback guidance in [BACKUP-RESTORE.md](BACKUP-RESTORE.md).

## 10. Useful commands

Run these from the project root:

| Command | Purpose |
|---|---|
| docker compose ps -a | Show service status and health |
| docker compose logs -f app | Follow application logs |
| docker compose logs --tail=200 nginx | View recent Nginx logs |
| docker compose up -d | Start the existing stack without forcing an image rebuild |
| docker compose up --build -d | Rebuild the image and start/update the stack |
| docker compose stop | Stop containers without removing them |
| docker compose start | Start stopped containers |
| docker compose down | Stop and remove containers and network, keeping the database volume |

**Do not run docker compose down -v unless you intentionally want to delete the named database volume.** Removing that volume deletes the SQLite database and the generated secret key stored there. It does not back up or restore the separate AI feedback directory.

## 11. Troubleshooting

### Docker socket permission denied

An error mentioning /var/run/docker.sock usually means your user does not have permission to access the Docker daemon.

Either keep using sudo:

~~~bash
sudo docker ps
sudo docker compose ps
~~~

Or add your user to the Docker group and refresh the group membership:

~~~bash
sudo usermod -aG docker "$USER"
newgrp docker
docker ps
~~~

If that does not work, log out and sign back in, then run groups and docker ps again. Remember that membership of the Docker group grants root-level privileges.

### Permission denied when creating or editing .env

Check ownership and permissions:

~~~bash
ls -ld .
ls -l .env
~~~

Make sure the project directory belongs to your user. If the .env file was accidentally created as root, repair only that file:

~~~bash
sudo chown "$USER":"$(id -gn)" .env
chmod 600 .env
~~~

Avoid using sudo to edit project files or create .env unless necessary.

### Permission denied when writing application data

The Compose file includes one-shot volume-init and generated-data-init services. Check their status and the application logs:

~~~bash
docker compose ps -a
docker compose logs --tail=200 app
~~~

You can run the permission preparation services again without removing application data:

~~~bash
docker compose run --rm --no-deps volume-init
docker compose run --rm --no-deps generated-data-init
docker compose up -d
~~~

Do not delete the named volume to solve a permissions problem.

### Application does not become healthy

Collect the following output before making changes:

~~~bash
docker compose ps -a
docker compose logs --tail=200 app
docker compose logs --tail=200 nginx
docker compose logs --tail=100 redis
~~~

Check that Docker has enough disk space and memory, that the image build completed, and that the app and Redis services become healthy before Nginx starts.

### Other devices cannot reach the application

1. Confirm that the application opens on the Ubuntu VM at http://localhost:8080.
2. Run hostname -I and use the VM's LAN IPv4 address, not a Docker network address.
3. Check the VirtualBox network mode. Bridged networking is normally required for direct access from other LAN devices.
4. Check the host/LAN firewall and the Docker forwarding firewall path. Do not expose port 8080 to the public Internet.

### Windows Docker Desktop shows the same client IP for different devices

This is a separate issue from whether the web page is reachable. Docker Desktop's virtual networking or an additional reverse proxy can cause Nginx to see a gateway/proxy address instead of the original client address. See the Windows client-IP section in [PRODUCTION-DEPLOYMENT.md](PRODUCTION-DEPLOYMENT.md). Test final IP-based lockout and audit attribution on the intended native Linux deployment.

For database backups, restoration, moving the system to a new machine and rollback, follow [BACKUP-RESTORE.md](BACKUP-RESTORE.md).
