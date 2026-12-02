# Backup, restore, update and recovery

This guide covers the data that must be protected when the Secure AI-Assisted IT Helpdesk is deployed with the repository's compose.yaml.

Run the commands from the repository root (the directory containing compose.yaml). The examples use Docker Compose v2.

If this deployment uses a non-default environment file such as .env.production, add --env-file .env.production immediately after docker compose in **every Compose command** in this guide. This ensures Compose uses the same deployment settings and secret each time.

> **Important:** Backups contain the helpdesk database, user information, ticket details, attachments, audit records, AI feedback and/or the Flask secret key. Store them in a restricted location, encrypt them when stored or transferred, and do not commit them to GitHub.

## 1. Understand what must be backed up

The application stores its persistent data in two different places:

| Data | Location | How it is stored |
|---|---|---|
| SQLite database (helpdesk.db) | /app/backend/instance inside the app container | Named Docker volume: helpdesk_instance |
| Generated Flask secret key (secret_key), when no SECRET_KEY environment value is supplied | /app/backend/instance inside the app container | The same named Docker volume |
| AI feedback and generated training exports | backend/ai/data/generated on the deployment host | Host directory bind-mounted into the app container |
| Explicit deployment secret, when configured | .env or .env.production on the deployment host | Environment file; it is not automatically copied into the Docker volume |

The trained severity model is built into the Docker image. It can be recreated by rebuilding the image; it is not a substitute for backing up the generated feedback directory.

Back up **both** the instance directory and backend/ai/data/generated. Also save the environment file used by the deployment, if one exists, and record the Git commit that was deployed.

## 2. Create a backup

A backup should be taken before updating the application, changing Docker images, migrating to another machine, or making other significant changes.

The application is stopped briefly so SQLite data is copied consistently. The Docker container remains available after it is stopped, and Docker Compose cp can copy files from it.

### Ubuntu/Linux

Run these commands from the repository root:

~~~bash
BACKUP_ROOT="$HOME/helpdesk-backups"
STAMP="$(date +%Y%m%d-%H%M%S)"
BACKUP_DIR="$BACKUP_ROOT/$STAMP"

mkdir -p "$BACKUP_DIR"

# Stop web traffic and the application before copying the database.
docker compose stop nginx app

# Copy the database and the generated secret key from the named volume.
docker compose cp app:/app/backend/instance "$BACKUP_DIR/instance"

# Copy AI feedback and generated training exports from the host directory.
cp -a backend/ai/data/generated "$BACKUP_DIR/ai-generated"

# Save whichever environment files exist. These may contain the deployment secret.
if [ -f .env ]; then cp -p .env "$BACKUP_DIR/"; fi
if [ -f .env.production ]; then cp -p .env.production "$BACKUP_DIR/"; fi

# Record the exact application revision being backed up.
git rev-parse HEAD > "$BACKUP_DIR/git-commit.txt"

# Start the application again after the copies complete.
docker compose start app nginx

echo "Backup saved to: $BACKUP_DIR"
ls -la "$BACKUP_DIR"
~~~

### Windows PowerShell with Docker Desktop

Run these commands from the repository root:

~~~powershell
$BackupRoot = Join-Path $HOME "helpdesk-backups"
$Stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$BackupDir = Join-Path $BackupRoot $Stamp

New-Item -ItemType Directory -Path $BackupDir -Force | Out-Null

# Stop web traffic and the application before copying the database.
docker compose stop nginx app
if ($LASTEXITCODE -ne 0) { throw "Could not stop the application stack." }

# Copy the database and the generated secret key from the named volume.
docker compose cp app:/app/backend/instance (Join-Path $BackupDir "instance")
if ($LASTEXITCODE -ne 0) {
    docker compose start app nginx
    throw "Database/instance backup failed. The services have been started again."
}

# Copy AI feedback and generated training exports from the host directory.
Copy-Item -Path .\backend\ai\data\generated -Destination (Join-Path $BackupDir "ai-generated") -Recurse -Force

# Save whichever environment files exist. These may contain the deployment secret.
if (Test-Path .\.env) {
    Copy-Item .\.env -Destination $BackupDir
}
if (Test-Path .\.env.production) {
    Copy-Item .\.env.production -Destination $BackupDir
}

# Record the exact application revision being backed up.
git rev-parse HEAD | Set-Content -Path (Join-Path $BackupDir "git-commit.txt")

# Start the application again after the copies complete.
docker compose start app nginx
if ($LASTEXITCODE -ne 0) { throw "The backup was created, but the services did not start. Check docker compose logs." }

Write-Host "Backup saved to: $BackupDir"
Get-ChildItem -Recurse $BackupDir
~~~

If a copy command fails, check the error and start the services with docker compose start app nginx (or the same command with --env-file .env.production, if that is how the stack is configured).

**Protect the backup directory.** It includes sensitive data and may include the secret that signs application sessions. Do not put it inside the repository or upload it to a public location.

## 3. Restore a backup

Restore only when you intentionally want to replace the current application data with the selected backup. Restoring replaces the current database, generated secret key (if stored in the volume), and AI feedback with the versions captured at backup time. Tickets and feedback created after that backup will be lost.

Use a backup created by this project. Run the restore from the same repository root. If restoring on a new machine, first clone the repository and check out the Git revision recorded in git-commit.txt.

### Ubuntu/Linux

Set BACKUP_DIR to the full path of the backup folder you want to restore. Restore the environment file used by that deployment, if it was saved:

~~~bash
BACKUP_DIR="$HOME/helpdesk-backups/20261202-120000"

# Restore the same environment file if this deployment used one.
if [ -f "$BACKUP_DIR/.env" ]; then cp -p "$BACKUP_DIR/.env" .env; fi
if [ -f "$BACKUP_DIR/.env.production" ]; then cp -p "$BACKUP_DIR/.env.production" .env.production; fi

# Stop the stack. Keep the named volume; do not use "down -v".
docker compose stop nginx app

# Build the app image if this is a new machine, then ensure the app container
# and its named volume exist. The app container remains stopped.
docker compose build app
docker compose create --no-deps app

# Remove the current contents of the instance volume before restoring the snapshot.
docker compose run --rm --no-deps --user 0:0 --cap-add CHOWN --cap-add FOWNER --cap-add DAC_OVERRIDE --entrypoint sh app -c 'find /app/backend/instance -mindepth 1 -maxdepth 1 -exec rm -rf -- {} +'

# Copy the saved database and secret key into the instance volume.
docker compose cp "$BACKUP_DIR/instance/." app:/app/backend/instance/

# Run the repository's permission initializer for the named volume.
docker compose run --rm --no-deps volume-init

# Replace the host-side AI feedback directory with the saved version.
rm -rf backend/ai/data/generated
mkdir -p backend/ai/data
cp -a "$BACKUP_DIR/ai-generated" backend/ai/data/generated

# Repair ownership and permissions on the generated-data directory.
docker compose run --rm --no-deps generated-data-init

# Start the restored application.
docker compose up --build -d
docker compose ps -a
docker compose logs --tail=200 app nginx
~~~

### Windows PowerShell with Docker Desktop

Set $BackupDir to the full path of the backup folder. Restore the same environment file used by the deployment, if it was saved:

~~~powershell
$BackupDir = Join-Path $HOME "helpdesk-backups\20261202-120000"

# Restore the same environment file if this deployment used one.
if (Test-Path (Join-Path $BackupDir ".env")) {
    Copy-Item (Join-Path $BackupDir ".env") -Destination .\.env -Force
}
if (Test-Path (Join-Path $BackupDir ".env.production")) {
    Copy-Item (Join-Path $BackupDir ".env.production") -Destination .\.env.production -Force
}

# Stop the stack. Keep the named volume; do not use "down -v".
docker compose stop nginx app

# Build the app image if this is a new machine, then ensure the app container
# and its named volume exist. The app container remains stopped.
docker compose build app
docker compose create --no-deps app

# Remove the current contents of the instance volume before restoring the snapshot.
docker compose run --rm --no-deps --user 0:0 --cap-add CHOWN --cap-add FOWNER --cap-add DAC_OVERRIDE --entrypoint sh app -c "find /app/backend/instance -mindepth 1 -maxdepth 1 -exec rm -rf -- {} +"
if ($LASTEXITCODE -ne 0) { throw "Could not prepare the instance volume." }

# Copy the saved database and secret key into the instance volume.
docker compose cp (Join-Path $BackupDir "instance/.") app:/app/backend/instance/
if ($LASTEXITCODE -ne 0) { throw "Could not restore the instance backup." }

# Run the repository's permission initializer for the named volume.
docker compose run --rm --no-deps volume-init
if ($LASTEXITCODE -ne 0) { throw "Could not repair instance-volume permissions." }

# Replace the host-side AI feedback directory with the saved version.
if (Test-Path .\backend\ai\data\generated) {
    Remove-Item .\backend\ai\data\generated -Recurse -Force
}
Copy-Item -Path (Join-Path $BackupDir "ai-generated") -Destination .\backend\ai\data\generated -Recurse -Force

# Repair ownership and permissions on the generated-data directory.
docker compose run --rm --no-deps generated-data-init
if ($LASTEXITCODE -ne 0) { throw "Could not repair generated-data permissions." }

# Start the restored application.
docker compose up --build -d
docker compose ps -a
docker compose logs --tail=200 app nginx
~~~

If the deployment uses .env.production, add --env-file .env.production after docker compose in **every** Compose command in the restore procedure. Do the same for any other non-default Compose environment file. The same project name and Compose configuration must be used so the commands attach to the correct named volume.

### Verify the restored system

After the containers become healthy:

1. Open the application at http://localhost:8080 on the Docker host.
2. Sign in with an account that existed at the backup time.
3. Confirm that expected tickets, attachments, users and audit records are present.
4. Confirm that the AI feedback files exist under backend/ai/data/generated.
5. If the backup used an explicit .env or .env.production, confirm that the same file and SECRET_KEY are in use.
6. Test ticket creation, ticket updates and AI severity predictions.

Do not assume the restore succeeded only because the containers started. Check the actual records and generated files.

## 4. Safe application updates

Back up the application before updating it. Database initialization and migration scripts run when the app container starts. A newer version may change the database schema, and an older application version may not work with a database that has already been migrated.

From the repository root:

~~~bash
# Check for local changes before switching branches or pulling.
git status --short

# Use the deployment branch and retrieve its latest changes.
git switch main
git pull --ff-only origin main

# Rebuild the image and recreate services as required.
docker compose up --build -d

# Check service health and recent logs.
docker compose ps -a
docker compose logs --tail=200 app nginx
~~~

Do not discard local changes just to make the update command work. Review or save them first. Keep the existing helpdesk_instance volume and the generated-data directory. Ordinary updates must not use docker compose down -v.

For a Windows deployment using .env.production, add --env-file .env.production after docker compose to each Compose command.

## 5. Rollback after a failed update

1. Stop the application: docker compose stop nginx app.
2. Find the known-good Git commit recorded in the pre-update backup's git-commit.txt.
3. Check out that exact revision. For example: git switch --detach <known-good-commit>.
4. Rebuild the application image: docker compose build app.
5. Start the application: docker compose up --build -d.
6. Check docker compose ps -a and docker compose logs --tail=200 app nginx.

A code rollback does **not** automatically reverse database migrations. If the newer version changed the database schema, or the older version does not work with the current database, restore the complete pre-update backup using Section 3. That also restores the tickets and AI feedback to the backup time, so any changes made after the backup will be lost.

Do not use git reset --hard or docker compose down -v as routine rollback steps. The former can discard local work; the latter deletes the named database volume.

## 6. Data retention and backup checklist

- Keep more than one recent backup, and periodically copy a backup to a separate protected device or storage location.
- Encrypt backups at rest and during transfer.
- Restrict access to backups because they contain employee, ticket and authentication-related information.
- Back up after important data changes as well as before deployments.
- Periodically test restoration on a separate test installation.
- Keep the backup's Git commit and matching environment file with the backup.
- Never commit backups, database files, generated ticket exports, environment files or secret keys to GitHub.

Useful Docker references:

- [Docker Compose cp command](https://docs.docker.com/reference/cli/docker/compose/cp/)
- [Docker volumes: back up, restore and migrate data](https://docs.docker.com/engine/storage/volumes/#back-up-restore-or-migrate-data-volumes)
