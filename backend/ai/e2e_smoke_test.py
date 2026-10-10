"""
End-to-end test through the REAL Flask app: create tickets, view them as staff and as
an employee, auto-assess, run assessments, give Correct/Incorrect feedback, resolve a
ticket, export the feedback and read it back.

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
from models import AIPrediction, Role, Ticket, User
from werkzeug.security import generate_password_hash

with app.app_context():
    for name, role in [("emp", "Employee"), ("agent", "IT Support")]:
        r = db.session.execute(db.select(Role).where(Role.name == role)).scalar_one()
        db.session.add(User(username=name, email=name + "@example.com",
                            password_hash=generate_password_hash("Passw0rd!x"), role_id=r.id, is_active=True))
    db.session.commit()

failures = []
def check(name, cond, extra=""):
    print(("[PASS] " if cond else "[FAIL] ") + name + ("" if cond or not extra else "  -> " + str(extra)))
    if not cond: failures.append(name)

def login(c, user):
    r = c.post("/api/auth/login", json={"username": user, "password": "Passw0rd!x"})
    assert r.status_code == 200, r.get_json()

def create(c, title, desc):
    r = c.post("/api/tickets", data={"title": title, "description": desc, "category": "Hardware"})
    assert r.status_code == 201, (r.status_code, r.get_json())

def get(c, n): return c.get("/api/tickets/" + n).get_json().get("ticket") or {}
def rows(title):
    t = db.session.execute(db.select(Ticket).where(Ticket.title == title)).scalar_one()
    return t, len(t.ai_predictions)

with app.test_client() as emp:
    login(emp, "emp")
    create(emp, "Computer is on fire", "the computer cought on fire")
    create(emp, "unauthorize access", "someone get access to the admin user(how can I remove them?)")
    create(emp, "Printer jam", "Printer on floor 2 jammed, another one works")
    create(emp, "Wifi", "Wifi does not connect to my work computer")
    create(emp, "Closing", "keyboard key sticks sometimes")
    with mock.patch("ai.severity_model.predict_severity", side_effect=RuntimeError("boom")):
        create(emp, "NoAI", "scrolls slowly")
check("ticket creation survives an AI failure", True)

with app.app_context():
    tk = {t.title: t for t in db.session.execute(db.select(Ticket)).scalars()}
    num = {k: v.ticket_number for k, v in tk.items()}
    ai = {k: (v.ai_predictions[0].predicted_severity if v.ai_predictions else None) for k, v in tk.items()}
    check("exactly ONE prediction per ticket at creation",
          all(len(tk[t].ai_predictions) == 1 for t in ("Computer is on fire", "unauthorize access", "Printer jam", "Wifi", "Closing")))
    check("no prediction row when the AI failed", len(tk["NoAI"].ai_predictions) == 0)
    check("failed AI falls back to Medium priority", tk["NoAI"].priority == "Medium")
    check("initial priority equals the AI severity", all(tk[t].priority == ai[t] for t in ("Computer is on fire", "Printer jam", "Wifi")))
    check("fire ticket is High or above", tk["Computer is on fire"].priority in ("High", "Critical"))
    check("admin-access ticket is Critical", tk["unauthorize access"].priority == "Critical")

with app.test_client() as emp:
    login(emp, "emp")
    check("employee never receives aiPrediction", "aiPrediction" not in get(emp, num["Printer jam"]))
    check("employee: ai-assess is 403", emp.post(f"/api/tickets/{num['Printer jam']}/ai-assess").status_code == 403)
    check("employee: ai-feedback is 403", emp.post(f"/api/tickets/{num['Printer jam']}/ai-feedback", json={"feedback": "correct"}).status_code == 403)

with app.test_client() as anon:
    check("anonymous: ai-assess is 401", anon.post(f"/api/tickets/{num['Printer jam']}/ai-assess").status_code == 401)

with app.test_client() as ag:
    login(ag, "agent")

    fire = get(ag, num["Computer is on fire"])
    check("staff see the safetyHazard flag", (fire.get("aiPrediction") or {}).get("safetyHazard") is True)
    check("flags: canConfirmPriority / canRunAIAssessment / aiSetInitialPriority",
          fire.get("canConfirmPriority") is True and fire.get("canRunAIAssessment") is True and fire.get("aiSetInitialPriority") is True,
          {k: fire.get(k) for k in ("canConfirmPriority", "canRunAIAssessment", "aiSetInitialPriority")})

    # auto-assessment when staff open a ticket that has no prediction
    noai = get(ag, num["NoAI"])
    check("opening a ticket with no prediction auto-assesses it", (noai.get("aiPrediction") or {}).get("severity") is not None)
    check("a late assessment is flagged: the AI did not choose the priority", noai.get("aiSetInitialPriority") is False, noai.get("aiSetInitialPriority"))
    get(ag, num["NoAI"])
    with app.app_context():
        check("re-opening does not add predictions", rows("NoAI")[1] == 1, rows("NoAI")[1])

    # manual assessment
    r = ag.post(f"/api/tickets/{num['Printer jam']}/ai-assess")
    check("/ai-assess works for staff", r.status_code == 200, r.get_json())
    with app.app_context():
        check("a re-run keeps history (2 rows) and the ticket still shows one assessment", rows("Printer jam")[1] == 2)
    check("a re-run does not flag the ticket as late", get(ag, num["Printer jam"]).get("aiSetInitialPriority") is True)

    # feedback: Correct
    r = ag.post(f"/api/tickets/{num['Printer jam']}/ai-feedback", json={"feedback": "correct"})
    check("Correct accepted when the priority equals the AI", r.status_code == 200, r.get_json())
    check("ticket is marked reviewed", get(ag, num["Printer jam"]).get("priorityReviewed") is True)
    check("a second feedback is refused (409)", ag.post(f"/api/tickets/{num['Printer jam']}/ai-feedback", json={"feedback": "correct"}).status_code == 409)

    # feedback: Incorrect
    pick = "Low" if ai["Wifi"] != "Low" else "Medium"
    r = ag.post(f"/api/tickets/{num['Wifi']}/ai-feedback", json={"feedback": "incorrect", "corrected_priority": pick})
    check("Incorrect accepted and changes the priority", r.status_code == 200 and get(ag, num["Wifi"]).get("priority") == pick, r.get_json())
    check("Incorrect with the AI's own priority is refused (400)",
          ag.post(f"/api/tickets/{num['Fire'] if 'Fire' in num else num['Computer is on fire']}/ai-feedback",
                  json={"feedback": "incorrect", "corrected_priority": ai["Computer is on fire"]}).status_code == 400)

    # Correct refused when the staff priority differs from the AI
    ag.patch("/api/tickets/" + num["Computer is on fire"], json={"priority": "Low"})
    r = ag.post(f"/api/tickets/{num['Computer is on fire']}/ai-feedback", json={"feedback": "correct"})
    check("Correct is refused with a clear message when priority differs", r.status_code == 400 and "AI predicted" in str(r.get_json()), r.get_json())

    # closed ticket: feedback recorded, priority untouched
    before = get(ag, num["Closing"])["priority"]
    r = ag.patch("/api/tickets/" + num["Closing"], json={"status": "Resolved", "comment": "done"})
    check("ticket can be resolved", r.status_code == 200, r.get_json())
    target = "Critical" if before != "Critical" else "High"
    r = ag.post(f"/api/tickets/{num['Closing']}/ai-feedback", json={"feedback": "incorrect", "corrected_priority": target})
    check("feedback on a closed ticket is accepted", r.status_code == 200, r.get_json())
    after = get(ag, num["Closing"])["priority"]
    check("...but the closed ticket's priority is NOT modified", after == before, f"{before} -> {after}")

with app.app_context():
    import export_training_data as ex
    out = Path("export_test.jsonl")
    written, _ = ex.export_training_data(out, labeled_only=True)
    recs = {r["title"]: r for r in map(json.loads, out.read_text(encoding="utf-8").splitlines())}
    check("export contains the staff-reviewed tickets", {"Printer jam", "Wifi", "Closing"} <= set(recs), sorted(recs))
    check("export: Correct => decision correct/confirmed and ai_agreed", recs["Printer jam"]["ai_agreed"] is True and recs["Printer jam"]["decision"] == "confirmed")
    check("export: Incorrect => label is the corrected priority", recs["Wifi"]["decision"] == "incorrect" and recs["Wifi"]["label"] == pick)
    check("export: closed-ticket correction keeps the label", recs["Closing"]["label"] == target)
    check("export: duplicates collapsed (re-assessed ticket has one prediction)", len(recs["Printer jam"]["ai"]["predictions"]) == 1)

rep = subprocess.run([sys.executable, "ai/feedback_report.py", "--file", "export_test.jsonl"], capture_output=True, text=True)
check("feedback report runs on the export", rep.returncode == 0 and "Agreement" in rep.stdout, rep.stdout[-300:] + rep.stderr[-300:])

raise SystemExit(1 if failures else 0)
'''


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "backend"
        shutil.copytree(BACKEND, work, ignore=shutil.ignore_patterns("instance", "venv", "__pycache__", "*.db", "generated", "*.joblib"))
        subprocess.run([sys.executable, "ai/train_severity_model.py", "--fast"], cwd=work, capture_output=True, check=True)
        result = subprocess.run([sys.executable, "-c", CHILD], cwd=work, capture_output=True, text=True)
        print("\n".join(l for l in result.stdout.splitlines() if l.startswith("[")))
        if result.returncode:
            print(result.stderr[-2500:])
        return result.returncode


if __name__ == "__main__":
    sys.exit(main())
