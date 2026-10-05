import os
import subprocess
import sys
from pathlib import Path


# =========================================================
# PATHS
# =========================================================

PROJECT_DIR = (
    Path(__file__).resolve().parent
)

BACKEND_DIR = (
    PROJECT_DIR /
    "backend"
)


# =========================================================
# RUN A BACKEND SCRIPT
# =========================================================

def run_backend_script(
    script_name
):

    print(
        f"[DOCKER] Running {script_name}..."
    )


    result = subprocess.run(
        [
            sys.executable,
            script_name
        ],
        cwd=BACKEND_DIR
    )


    if result.returncode != 0:

        print(
            f"[DOCKER] {script_name} failed."
        )

        sys.exit(
            result.returncode
        )


# =========================================================
# INITIALIZE DATABASE
# =========================================================

run_backend_script(
    "init_db.py"
)


# =========================================================
# APPLY DATABASE MIGRATIONS
# =========================================================

run_backend_script(
    "migrate_db.py"
)


# =========================================================
# START FLASK
# =========================================================

print(
    "[DOCKER] Starting Secure IT Helpdesk..."
)


# Replace this process with Flask so Docker can forward
# stop signals directly to the Flask process.
os.chdir(
    BACKEND_DIR
)


os.execv(
    sys.executable,
    [
        sys.executable,
        "app.py"
    ]
)
