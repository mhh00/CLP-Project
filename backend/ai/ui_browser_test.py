"""
Realistic UI test: loads the REAL ticket page (HTML + scripts) in a simulated browser (jsdom)
against the REAL Flask app, then clicks through the AI Severity panel: Correct, Incorrect,
validation errors, late assessment, closed tickets, "AI down" + Run, employee view.

Needs Node.js (with npm) and an internet connection for `npm install jsdom` (done once per run
in a temp folder). Runs on a throw-away copy, so your database is untouched.

    python ai/ui_browser_test.py
"""
from __future__ import annotations

import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
FRONTEND = BACKEND.parent / "frontend"
AI_DIR = BACKEND / "ai"


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main() -> int:
    node, npm = shutil.which("node"), shutil.which("npm")
    if not node or not npm:
        print("SKIPPED: Node.js and npm are required for the browser test.")
        return 0

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        work = root / "backend"
        ignore = shutil.ignore_patterns("instance", "venv", "__pycache__", "*.db", "generated", "*.joblib", "node_modules")
        shutil.copytree(BACKEND, work, ignore=ignore)
        shutil.copytree(FRONTEND, root / "frontend", ignore=ignore)
        subprocess.run([sys.executable, "ai/train_severity_model.py", "--fast"], cwd=work, capture_output=True, check=True)

        tools = root / "tools"
        tools.mkdir()
        print("Installing jsdom (one-off, in a temp folder)...")
        subprocess.run([npm, "init", "-y"], cwd=tools, capture_output=True, check=True)
        subprocess.run([npm, "install", "jsdom"], cwd=tools, capture_output=True, check=True)
        shutil.copy(AI_DIR / "ui_browser_test.js", tools / "ui_browser_test.js")

        port = free_port()
        env = {**os.environ, "PORT": str(port), "AI_DOWN_FILE": str(root / "ai_down"), "NUMS_FILE": str(root / "nums.json"),
               "BASE_URL": f"http://127.0.0.1:{port}"}
        log = (root / "server.log").open("w")
        server = subprocess.Popen([sys.executable, str(AI_DIR / "ui_browser_server.py")], cwd=work, env=env, stdout=log, stderr=subprocess.STDOUT)
        try:
            deadline = time.time() + 90
            while time.time() < deadline:
                if "READY" in (root / "server.log").read_text(errors="ignore"):
                    break
                if server.poll() is not None:
                    print((root / "server.log").read_text(errors="ignore")[-2000:])
                    return 1
                time.sleep(0.5)
            else:
                print("Server did not start in time.")
                return 1

            result = subprocess.run([node, "ui_browser_test.js"], cwd=tools, env=env, capture_output=True, text=True, timeout=240)
            print(result.stdout)
            if result.returncode:
                print(result.stderr[-2000:])
            return result.returncode
        finally:
            server.terminate()
            try:
                server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server.kill()
            log.close()


if __name__ == "__main__":
    sys.exit(main())
