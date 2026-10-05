import os
import secrets
import subprocess
import sys
from pathlib import Path


# =========================================================
# PATHS
# =========================================================

BASE_DIR = Path(
    __file__
).resolve().parent


INSTANCE_DIR = (
    BASE_DIR /
    "instance"
)


SECRET_FILE = (
    INSTANCE_DIR /
    "secret_key"
)


# =========================================================
# CREATE INSTANCE DIRECTORY
# =========================================================

INSTANCE_DIR.mkdir(
    parents=True,
    exist_ok=True
)


# =========================================================
# LOAD OR CREATE SECRET KEY
# =========================================================

if SECRET_FILE.exists():

    secret_key = (
        SECRET_FILE
        .read_text(
            encoding="utf-8"
        )
        .strip()
    )

else:

    secret_key = (
        secrets.token_urlsafe(64)
    )

    SECRET_FILE.write_text(
        secret_key,
        encoding="utf-8"
    )


# =========================================================
# FLASK ENVIRONMENT
# =========================================================

os.environ["SECRET_KEY"] = secret_key

os.environ["FLASK_APP"] = "app.py"

os.environ["FLASK_DEBUG"] = "1"


# =========================================================
# VIRTUAL ENVIRONMENT PYTHON
# =========================================================

if sys.platform == "win32":

    venv_python = (
        BASE_DIR /
        "venv" /
        "Scripts" /
        "python.exe"
    )

else:

    venv_python = (
        BASE_DIR /
        "venv" /
        "bin" /
        "python"
    )


if venv_python.exists():

    python_executable = (
        str(venv_python)
    )

else:

    print(
        "[WARNING] Virtual environment was not found."
    )

    print(
        "Using the current Python interpreter."
    )

    python_executable = (
        sys.executable
    )


# =========================================================
# START FLASK
# =========================================================

print(
    "Starting Secure IT Helpdesk..."
)

print(
    "Flask environment: development"
)

print(
    f"Python: {python_executable}"
)


try:

    result = subprocess.run(
        [
            python_executable,
            "app.py"
        ],
        cwd=BASE_DIR
    )

    sys.exit(
        result.returncode
    )


except KeyboardInterrupt:

    print(
        "\nServer stopped."
    )

    sys.exit(
        0
    )