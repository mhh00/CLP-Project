# Ubuntu Linux deployment (HTTP-only)

This guide explains how to run the Secure AI-Assisted IT Helpdesk Management System on an Ubuntu VM using Docker Engine and Docker Compose. It uses the repository's standard compose.yaml; TLS is not configured in this procedure.

> **Important:** This is an HTTP-only controlled-LAN deployment. Browser traffic is not encrypted. Do not use real employee credentials, confidential ticket details, or sensitive attachments unless the organisation has explicitly accepted this risk and approved the deployment. Do not expose port 8080 through public router port forwarding.

## 1. Install Docker Engine and Compose

Skip this section if Docker Engine and the Compose v2 plugin are already installed.

On Ubuntu versions where the packages are available in the configured repositories, install them with:

~~~bash
sudo apt update
sudo apt install -y docker.io docker-compose-v2
sudo systemctl enable --now docker
~~~

Check that both commands are available:

~~~bash
docker --version
docker compose version
sudo systemctl status docker --no-pager
~~~

If Ubuntu cannot find docker-compose-v2, use Docker's official Ubuntu apt repository and install Docker CE with the Compose plugin. Follow the current [official Docker Engine installation instructions for Ubuntu](https://docs.docker.com/engine/install/ubuntu/). The packages from that repository are docker-ce, docker-ce-cli, containerd.io, docker-buildx-plugin, and docker-compose-plugin.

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

## 2. Check the Ubuntu system clock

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

## 3. Open the project and create the secret key

Open a terminal in the cloned repository's root directory (the directory containing compose.yaml). For example:

~~~bash
cd ~/CLP-Project
~~~

If you have not already updated the normal deployment branch, make sure you are using main and that your local working tree has no changes you need to keep:

~~~bash
git status
git switch main
git pull --ff-only origin main
~~~

Create a random Flask secret key in a root-level .env file:

~~~bash
if [ ! -f .env ]; then
    umask 077
    printf 'SECRET_KEY=%s\n' "$(python3 -c 'import secrets; print(secrets.token_urlsafe(64))')" > .env
    chmod 600 .env
    echo "Created .env with a new secret key."
else
    echo ".env already exists; keeping the existing secret key."
fi
~~~

Compose automatically reads .env from the project root when it processes compose.yaml. The repository's .gitignore already excludes .env and .env.*. Do not commit this file or share its contents. Keep the same secret key when restarting or updating the deployment; generating a new one can invalidate existing sessions.

## 4. Build and start the helpdesk

From the project root, run:

~~~bash
docker compose up --build -d
~~~

The first build can take a few minutes. It installs the Python dependencies, including scikit-learn, and trains the ticket-severity model as part of the image build.

Check the containers:

~~~bash
docker compose ps -a
~~~

Follow the application logs while it starts:

~~~bash
docker compose logs -f app
~~~

Press Ctrl+C to stop watching the logs; this does not stop the containers.

Wait until the app service reports healthy in docker compose ps. The volume-init service is expected to finish with an Exited (0) status after it prepares the persistent data volume.

If the application does not become healthy, inspect the logs:

~~~bash
docker compose logs --tail=200 app
docker compose logs --tail=200 nginx
~~~

## 5. Open the helpdesk

### From the Ubuntu VM

Open this address in a browser on the VM:

http://localhost:8080

You can also test the response from the terminal:

~~~bash
curl -I http://127.0.0.1:8080/
~~~

### From another computer

Find the VM's IP addresses:

~~~bash
hostname -I
~~~

Use the VM's LAN IPv4 address (usually an address on the same subnet as the other computers), not a Docker bridge address. Then open:

~~~text
http://VM_IP:8080
~~~

For example, if the VM's LAN address is 192.168.1.150, use http://192.168.1.150:8080.

### VirtualBox network mode

VirtualBox normally starts VMs with NAT networking.

- **Bridged Adapter:** usually the simplest option when other devices on the LAN need to reach the VM. The VM receives its own LAN address through DHCP. Find the current address with hostname -I.
- **NAT:** the VM can usually reach the Internet, but other devices cannot normally connect directly to the VM's private NAT address. A VirtualBox port-forwarding rule can make port 8080 reachable from the host computer. For access from other LAN devices, use Bridged networking or a network design that routes traffic to the VM.

The VM's DHCP address can change. For a short test, use its current address. For a longer LAN trial, arrange a DHCP reservation or an internal DNS record with the network administrator.

### Firewall warning

Check whether UFW is enabled:

~~~bash
sudo ufw status verbose
~~~

**Do not rely on a normal ufw allow rule alone to restrict Docker's published port 8080.** Docker's port-publishing rules can divert forwarded traffic before it reaches the UFW rules. Restricting access to a trusted LAN subnet requires an appropriate rule in Docker's forwarding firewall path (for example, the DOCKER-USER chain when using Docker's iptables backend), or another firewall configuration tested with Docker. See Docker's [packet-filtering and firewall documentation](https://docs.docker.com/engine/network/packet-filtering-firewalls/) before exposing the service to other devices.

Until the firewall restriction has been configured and tested, keep the VM on a trusted private network and do not configure public Internet port forwarding.

## 6. Log in and create test accounts

A **fresh database** is initialized with this default administrator account:

- Username: admin
- Password: admin

Sign in and change the default password immediately, before allowing anyone else to access the application. This default is created only when the database contains no users; an existing database keeps its existing accounts.

To create the sample Employee and IT Support accounts, run:

~~~bash
docker compose exec app python seed_users.py
~~~

The script is located in backend/seed_users.py inside the container. It prompts for a password and confirmation for each account it needs to create. It also includes an Administrator account in its list, but it skips any account that already exists (including the initial admin account).

Use strong, unique passwords for all accounts. These are sample accounts for testing, not accounts to share between staff.

## 7. Run the security checks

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

Also test the main application workflow manually: Employee login, ticket submission and attachment upload, IT Support ticket management, Administrator reauthentication, User Management, audit logs, and logout. Repeat the browser checks from another trusted LAN device.

## Useful commands

Run these from the project root:

| Command | Purpose |
|---|---|
| docker compose ps | Show service status and health |
| docker compose logs -f app | Follow application logs |
| docker compose logs nginx | View Nginx logs |
| docker compose up -d | Start the existing stack |
| docker compose down | Stop and remove containers and network, keeping the database volume |

**Do not run docker compose down -v unless you intentionally want to delete the named database volume.** Removing that volume deletes the SQLite database and application data.

## Troubleshooting: permission denied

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

Avoid using sudo to edit the project files or create .env unless necessary.

### Permission denied when running a script

Use the appropriate interpreter where possible, for example:

~~~bash
python3 backend/test_security_controls.py --base-url http://127.0.0.1:8080
~~~

For a shell script that must be executed directly, add its executable bit with chmod +x script-name.sh.

### Package installation permission denied

Use sudo for system package operations, for example sudo apt update and sudo apt install ....

If the build fails or the app never becomes healthy, collect the output of docker compose logs app and docker compose ps -a before troubleshooting further.
