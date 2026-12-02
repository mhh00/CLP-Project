# Configuration and environment variables

This document lists the environment variables used by the current application and Docker Compose configuration. The standard deployment can start without a manually created environment file, but administrators may provide an explicit Flask secret key.

Run Compose commands from the repository root, where compose.yaml is located.

## 1. Environment variable reference

| Variable | Application fallback | Current Compose value | Purpose / guidance |
|---|---|---|---|
| SECRET_KEY | No value by default; Flask generates and saves a random key in the instance directory if none is supplied | Value from the Compose environment, defaulting to empty when not supplied | Flask session-signing secret. Keep it stable and private. Use a strong random value for a managed deployment or allow the application to generate it in the persistent volume. |
| RATELIMIT_STORAGE_URI | memory:// | redis://redis:6379/0 | Storage backend used by Flask-Limiter. memory:// is for local single-process development only. The Compose deployment uses the private Redis service so rate-limit counters are shared by Gunicorn workers. |
| TRUSTED_PROXY_COUNT | 0 | 1 | Number of trusted proxy hops used by Flask ProxyFix. Compose trusts the single Nginx proxy in this stack. Do not increase this value unless the complete proxy chain is known and configured to overwrite untrusted forwarding headers. |
| SKIP_APP_DATABASE_INIT | 0 (false) | 1 | Prevents Flask workers from independently initializing the database. The Docker image command runs init_db.py and migrate_db.py before Gunicorn starts. Keep this enabled in the supplied Compose deployment. |
| FLASK_DEBUG | 0 (false) | 0 | Flask development debug switch when app.py is run directly. Keep disabled for deployment. backend/start.py is a development launcher and enables debug mode; do not use it as the Docker production startup command. |
| FLASK_HOST | 0.0.0.0 when app.py is run directly | Not set; Gunicorn is used in Docker | Host bind address for direct Flask development execution only. The Docker image uses Gunicorn with its bind address set in the Dockerfile. |
| WEB_CONCURRENCY | 2 in the Dockerfile | 2 | Number of Gunicorn worker processes. Change only after considering memory and CPU limits. |
| GUNICORN_THREADS | 4 in the Dockerfile | 4 | Number of threads per Gunicorn worker. Change only after testing expected concurrent load and resource usage. |

The Dockerfile also sets PYTHONDONTWRITEBYTECODE=1 and PYTHONUNBUFFERED=1. These are image-level Python runtime settings, not deployment secrets or normal per-installation options.

The supplied Compose file defines Redis limits and Nginx configuration directly in compose.yaml and deploy/nginx.conf. They are not configurable through a separate environment variable in the current implementation.

## 2. Secret key setup

### Option A: automatic persistent key

For the basic deployment, no environment file is required. Run:

~~~bash
docker compose up --build -d
~~~

If SECRET_KEY is not supplied, Flask generates a random key and saves it at:

~~~text
/app/backend/instance/secret_key
~~~

The file is stored inside the helpdesk_instance named Docker volume. It is reused after ordinary restarts and container rebuilds as long as the volume is preserved.

### Option B: provide an explicit key

Generate a strong random key:

~~~bash
python3 -c 'import secrets; print(secrets.token_urlsafe(64))'
~~~

Create a root-level .env file and set:

~~~text
SECRET_KEY=PASTE_THE_GENERATED_VALUE_HERE
~~~

On Windows, you can generate the value with:

~~~powershell
python -c "import secrets; print(secrets.token_urlsafe(64))"
~~~

Docker Compose automatically reads a file named .env from the project root. The repository excludes .env and .env.* from Git and the Docker build context. Never commit either file or share its contents.

For a file with a different name, such as .env.production, Compose must be told to load it:

~~~bash
docker compose --env-file .env.production up --build -d
~~~

Use --env-file .env.production on **every** Compose command for that deployment, not only on the first startup. The Windows deployment guide demonstrates this pattern.

Do not change the secret casually. Changing SECRET_KEY can invalidate existing sessions. Keep the active environment file or the generated instance/secret_key file in the protected backup set. See [BACKUP-RESTORE.md](BACKUP-RESTORE.md).

## 3. Port configuration is not an environment variable

The current Compose file publishes host TCP port 8080 to Nginx container port 80:

~~~yaml
nginx:
  ports:
    - "8080:80"
~~~

To use a different browser-facing port, edit the left-hand number in compose.yaml. For example, 8090:80 makes the application available at http://localhost:8090. Keep the container port at 80. The current Compose file does not use NGINX_HTTP_PORT_MAPPING.

After changing the mapping, recreate Nginx and update the host firewall rule and any test base URL:

~~~bash
docker compose up -d nginx
docker compose port nginx 80
~~~

See the [Ubuntu deployment guide](LINUX-DEPLOYMENT.md) or [Windows deployment guide](PRODUCTION-DEPLOYMENT.md) for full operating-system-specific steps.

## 4. Internal ports

| Component | Container port | Published to host? |
|---|---:|---|
| Nginx | 80 | Yes, default host port 8080 |
| Gunicorn / Flask app | 5000 | No |
| Redis | 6379 | No |

Do not expose the Flask or Redis ports directly. Browser traffic must enter through Nginx.

## 5. Safe configuration rules

- Keep SECRET_KEY private and stable.
- Use Redis-backed rate-limit storage for a multi-worker Compose deployment; do not change to memory:// for deployment.
- Do not increase TRUSTED_PROXY_COUNT to compensate for incorrect client IPs. Fix and test the actual proxy chain instead.
- Keep FLASK_DEBUG disabled outside local development.
- Do not publish the app or Redis port to the host.
- Back up the database volume, generated AI feedback, and the environment file used by the deployment.
- Recheck this table whenever compose.yaml, app.py or the Dockerfile changes.
