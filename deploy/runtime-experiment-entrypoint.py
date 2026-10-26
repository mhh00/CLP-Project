"""Startup wrapper for the experimental minimal runtime image.

The production image uses a shell to run the DB init, migration, and Gunicorn.
This image omits the shell, so keep the same order with Python subprocess calls.
Not used by the production Dockerfile or Docker Compose configuration.
"""

import os
import subprocess
import sys
from pathlib import Path
from shutil import which

APP_DIR = Path("/app/backend")


def main():
    for script in ("init_db.py", "migrate_db.py"):
        subprocess.run([sys.executable, script], cwd=APP_DIR, check=True)

    gunicorn = which("gunicorn")
    if not gunicorn:
        raise RuntimeError("Gunicorn executable was not installed in the experimental image.")

    command = [
        gunicorn,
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
    os.execvpe(gunicorn, command, os.environ)


if __name__ == "__main__":
    main()
