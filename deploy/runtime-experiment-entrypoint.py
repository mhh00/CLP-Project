"""Startup wrapper for the experimental minimal runtime image.

The production image uses a shell to run the DB init, migration, and Gunicorn.
This image omits the shell, so keep the same order with Python subprocess calls.
Not used by the production Dockerfile or Docker Compose configuration.
"""

import os
import subprocess
import sys
from pathlib import Path

APP_DIR = Path("/app/backend")


def main():
    for script in ("init_db.py", "migrate_db.py"):
        subprocess.run([sys.executable, script], cwd=APP_DIR, check=True)

    # Launch the module with the runtime interpreter instead of executing the
    # generated gunicorn script, whose builder-stage shebang may not exist in
    # the Distroless runtime's filesystem.
    command = [
        sys.executable,
        "-m", "gunicorn",
        "--bind", "0.0.0.0:5000",
        "--workers", os.environ.get("WEB_CONCURRENCY", "2"),
        "--worker-class", "gthread",
        "--threads", os.environ.get("GUNICORN_THREADS", "4"),
        "--timeout", "30",
        "--graceful-timeout", "10",
        "--keep-alive", "5",
        "--limit-request-line", "4094",
        "--limit-request-fields", "100",
        "--limit-request-field_size", "8190",
        "--max-requests", "2000",
        "--max-requests-jitter", "200",
        "app:app",
    ]
    os.execvpe(sys.executable, command, os.environ)


if __name__ == "__main__":
    main()
