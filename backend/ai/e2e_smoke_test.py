"""
End-to-end test through the REAL Flask app: create tickets, view them as staff and
employee, confirm / change priorities, export the feedback, and read it back.

Runs inside a throw-away copy of backend/ so your real database is never touched.
    python ai/e2e_smoke_test.py
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]

CHILD = r'''
import json, subprocess, sys, warnings
warnings.filterwarnings("ignore")
sys.path.insert(0, ".")
subprocess.run([sys.executable, "init_db.py"], capture_output=True)
from pathlib import Path
from unittest import mock
from app import app
from extensions import db
from models import AIPrediction, Role, Ticket, TicketHistory, User
from werkzeug.security import generate_password_hash

with app.app_context():
    for name, role in [("emp", "Employee"), ("agent", "IT Support")]:
        r = db.session.execute(db.select(Role).where(Role.name == role)).scalar_one()
        db.session.add(User(username=name, email=name + "@example.com",
                            password_hash=generate_password_hash("Passw0rd!x"), role_id=r.id, is_active=True))
    db.session.commit()

failures = []
def check(name, cond):
    print(("[PASS] " if cond else "[FAIL] ") + name)
    if not cond: failures.append(name)

def login(c, user):
    r = c.post("/api/auth/login", json={"username": user, "password": "Passw0rd!x"})
    assert r.status_code == 200, r.get_json()

def create(c, title, desc):
    r = c.post("/api/tickets", data={"title": title, "description": desc, "category": "Hardware"})
    assert r.status_code == 201, (r.status_code, r.get_json())

def get_ticket(c, number):
    return c.get("/api/tickets/" + number).get_json().get("ticket") or {}

with app.test_client() as emp:
    login(emp, "emp")
    create(emp, "Computer is on fire", "the computer cought on fire")
    create(emp, "unauthorize access", "someone get access to the admin user(how can I remove them?)")
    create(emp, "Printer jam", "Printer on floor 2 jammed, another one works")
    create(emp, "RAM steel", "Someone Stole my PC RAMs (DDR5 64GB)")
    with mock.patch("ai.severity_model.predict_severity", side_effect=RuntimeError("boom")):
        create(emp, "Mouse", "scrolls slowly")
    check("ticket creation survives an AI failure", True)

with app.app_context():
    tickets = {t.title: t for t in db.session.execute(db.select(Ticket)).scalars()}
    counts = {t: len(tk.ai_predictions) for t, tk in tickets.items()}
    check("exactly ONE prediction per ticket (duplicate-call bug fixed)",
          all(counts[t] == 1 for t in ("Computer is on fire", "unauthorize access", "Printer jam", "RAM steel")))
    check("no prediction row when the AI failed", counts["Mouse"] == 0)
    check("failed AI falls back to Medium priority", tickets["Mouse"].priority == "Medium")
    check("initial priority equals the AI severity",
          all(tickets[t].priority == tickets[t].ai_predictions[0].predicted_severity
              for t in ("Computer is on fire", "unauthorize access", "Printer jam", "RAM steel")))
    check("fire ticket is High or above", tickets["Computer is on fire"].priority in ("High", "Critical"))
    check("admin-access ticket is Critical", tickets["unauthorize access"].priority == "Critical")
    check("theft ticket is High or above", tickets["RAM steel"].priority in ("High", "Critical"))
    num = {t: tk.ticket_number for t, tk in tickets.items()}

with app.test_client() as emp:
    login(emp, "emp")
    check("employee never receives aiPrediction", "aiPrediction" not in get_ticket(emp, num["Printer jam"]))
    r = emp.patch("/api/tickets/" + num["Printer jam"], json={"priority": "Low", "confirm_priority": True})
    check("employee cannot confirm/change priority (403)", r.status_code == 403)

with app.test_client() as agent:
    login(agent, "agent")
    fire = get_ticket(agent, num["Computer is on fire"])
    check("staff see aiPrediction with safetyHazard", (fire.get("aiPrediction") or {}).get("safetyHazard") is True)
    check("staff may confirm and ticket is not yet reviewed",
          fire.get("canConfirmPriority") is True and fire.get("priorityReviewed") is False)

    for _ in range(2):
        r = agent.patch("/api/tickets/" + num["Computer is on fire"],
                        json={"priority": fire["priority"], "confirm_priority": True})
        assert r.status_code == 200, r.get_json()
    check("confirmation marks the ticket as reviewed",
          get_ticket(agent, num["Computer is on fire"]).get("priorityReviewed") is True)

    r = agent.patch("/api/tickets/" + num["Printer jam"], json={"priority": "High"})
    check("staff can change the priority", r.status_code == 200)

with app.app_context():
    fire_t = db.session.execute(db.select(Ticket).where(Ticket.title == "Computer is on fire")).scalar_one()
    actions = [h.action for h in fire_t.history if h.action.startswith("Priority")]
    check("duplicate confirmation is not stored twice", actions.count("Priority Confirmed") == 1)

    import export_training_data as ex
    out = Path("export_test.jsonl")
    written, _ = ex.export_training_data(out, labeled_only=True)
    recs = {r["title"]: r for r in map(json.loads, out.read_text(encoding="utf-8").splitlines())}
    check("export contains exactly the 2 staff-decided tickets", written == 2 and set(recs) == {"Computer is on fire", "Printer jam"})
    check("export marks the confirmation (agreed)", recs["Computer is on fire"]["decision"] == "confirmed" and recs["Computer is on fire"]["ai_agreed"] is True)
    check("export marks the change (disagreed)", recs["Printer jam"]["decision"] == "changed" and recs["Printer jam"]["ai_agreed"] is False)
    check("export holds one prediction per ticket", all(len(r["ai"]["predictions"]) == 1 for r in recs.values()))

rep = subprocess.run([sys.executable, "ai/feedback_report.py", "--file", "export_test.jsonl"], capture_output=True, text=True)
check("feedback report runs on the export", rep.returncode == 0 and "Agreement" in rep.stdout)

raise SystemExit(1 if failures else 0)
'''


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "backend"
        shutil.copytree(BACKEND, work, ignore=shutil.ignore_patterns("instance", "venv", "__pycache__", "*.db", "generated"))
        subprocess.run([sys.executable, "ai/train_severity_model.py", "--fast"], cwd=work, capture_output=True, check=True)
        result = subprocess.run([sys.executable, "-c", CHILD], cwd=work, capture_output=True, text=True)
        print("\n".join(l for l in result.stdout.splitlines() if l.startswith("[")))
        if result.returncode:
            print(result.stderr[-2000:])
        return result.returncode


if __name__ == "__main__":
    sys.exit(main())
