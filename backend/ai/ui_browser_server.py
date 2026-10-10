"""
Test server for ui_browser_test.py (not for production).

Seeds a throw-away database with an employee, an IT Support user and a few tickets, adds a
switch that makes the AI "go down" (create the file named by AI_DOWN_FILE), and serves the
real app and frontend on PORT.
"""
import json
import os
import subprocess
import sys
import warnings

warnings.filterwarnings("ignore")
sys.path.insert(0, ".")

subprocess.run([sys.executable, "init_db.py"], capture_output=True)

from unittest import mock  # noqa: E402

import ai.severity_model as severity_model  # noqa: E402
from app import app  # noqa: E402
from extensions import db  # noqa: E402
from models import Role, Ticket, User  # noqa: E402
from werkzeug.security import generate_password_hash  # noqa: E402

AI_DOWN_FILE = os.environ["AI_DOWN_FILE"]
_real_predict = severity_model.predict_severity


def _switchable_predict(*args, **kwargs):
    if os.path.exists(AI_DOWN_FILE):
        raise RuntimeError("AI is down (test switch)")
    return _real_predict(*args, **kwargs)


severity_model.predict_severity = _switchable_predict

with app.app_context():
    for name, role in [("emp", "Employee"), ("agent", "IT Support")]:
        r = db.session.execute(db.select(Role).where(Role.name == role)).scalar_one()
        db.session.add(User(username=name, email=name + "@example.com",
                            password_hash=generate_password_hash("Passw0rd!x"), role_id=r.id, is_active=True))
    db.session.commit()


def make(client, title, description):
    r = client.post("/api/tickets", data={"title": title, "description": description, "category": "Hardware"})
    assert r.status_code == 201, r.get_json()


with app.test_client() as c:
    c.post("/api/auth/login", json={"username": "emp", "password": "Passw0rd!x"})
    make(c, "Printer jam", "Printer on floor 2 jammed, another one works")
    make(c, "Wifi", "Wifi does not connect to my work computer")
    make(c, "Fire", "the computer cought on fire")
    make(c, "Third", "keyboard key sticks")
    with mock.patch("ai.severity_model.predict_severity", side_effect=RuntimeError("boom")):
        make(c, "NoAI", "scrolls slowly")

with app.app_context():
    numbers = {t.title: t.ticket_number for t in db.session.execute(db.select(Ticket)).scalars()}

with open(os.environ["NUMS_FILE"], "w") as handle:
    json.dump(numbers, handle)

print("READY", flush=True)
app.run(host="127.0.0.1", port=int(os.environ["PORT"]), use_reloader=False, threaded=True)
