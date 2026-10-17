"""
Where am I in the AI phase?   Run from backend/:

    python ai/progress_check.py                 # quick: looks at your files and data
    python ai/progress_check.py --run-gates     # also runs the evaluation (about 1 minute)

It prints one line per step: [DONE], [TODO] or [WARN], and ends with the next thing to do.
The numbered steps match AI_PHASE_GUIDE.md.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
AI = BACKEND / "ai"
DATA = AI / "data"
FRONTEND = BACKEND.parent / "frontend"
LABELS = ["Low", "Medium", "High", "Critical"]

# Targets used by the guide. Adjust them if your supervisor expects different numbers.
TARGET_HUMAN_TRAIN = 150
TARGET_HUMAN_TEST = 100
TARGET_PER_CLASS_TRAIN = 15
TARGET_PER_CLASS_TEST = 10
TARGET_STAFF_DECISIONS = 50
REQUIRED_DECISIONS = 6          # open questions in LABELING_GUIDE.md


class Report:
    def __init__(self):
        self.lines = []
        self.next_action = None

    def add(self, status: str, step: str, text: str, action: str | None = None):
        self.lines.append((status, step, text))
        if status != "DONE" and action and self.next_action is None:
            self.next_action = f"Step {step}: {action}"

    def show(self):
        print()
        for status, step, text in self.lines:
            print(f"[{status:4}] {step:>4}  {text}")
        print()


def count_csv(path: Path, label_col: str) -> dict | None:
    if not path.exists():
        return None
    import pandas as pd

    df = pd.read_csv(path).fillna("")
    counts = df[label_col].astype(str).str.strip().str.title().value_counts().reindex(LABELS).fillna(0).astype(int)
    return {"n": int(len(df)), "per_class": counts.to_dict()}


def file_contains(path: Path, pattern: str) -> bool:
    try:
        return re.search(pattern, path.read_text(encoding="utf-8", errors="ignore")) is not None
    except OSError:
        return False


def route_block(source: str, route: str) -> str:
    start = source.find(route)
    if start < 0:
        return ""
    nxt = source.find("@tickets_bp.route(", start + 10)
    return source[start: nxt if nxt > 0 else len(source)]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-gates", action="store_true", help="also run evaluate_severity.py")
    a = ap.parse_args()
    r = Report()

    # ---- Step 1: the system works
    model = AI / "models" / "severity_model.joblib"
    report_file = AI / "models" / "training_report.json"
    if model.exists() and report_file.exists():
        info = json.loads(report_file.read_text())
        cv = info.get("groupedCrossValidation", {}).get("mlPlusRules", {}).get("accuracy")
        r.add("DONE", "1", f"Model trained (grouped CV accuracy {cv:.0%})" if cv else "Model trained")
    else:
        r.add("TODO", "1", "No trained model found", "run: python ai/train_severity_model.py")

    # ---- Step 2: label policy
    guide = AI / "LABELING_GUIDE.md"
    decided = len(re.findall(r"(?m)^\s*DECIDED:", guide.read_text(encoding="utf-8", errors="ignore"))) if guide.exists() else 0
    if decided >= REQUIRED_DECISIONS:
        r.add("DONE", "2", f"Labeling policy decided ({decided} DECIDED lines in LABELING_GUIDE.md)")
    else:
        r.add("TODO", "2", f"Labeling policy: {decided} of {REQUIRED_DECISIONS} open questions answered in LABELING_GUIDE.md",
              f"answer the {REQUIRED_DECISIONS} open questions in ai/LABELING_GUIDE.md with your supervisor: write a line starting DECIDED: under each")

    # ---- Step 3/4: human-labeled data
    train = count_csv(DATA / "human_train.csv", "label")
    test = count_csv(DATA / "holdout_human.csv", "expected")
    if train is None:
        r.add("TODO", "3-4", "No human-labeled tickets yet (data/human_train.csv missing)",
              "generate tickets with data_generation/GENERATOR_PROMPT.md, label them, then run import_labeled_tickets.py")
    else:
        low = [k for k, v in train["per_class"].items() if v < TARGET_PER_CLASS_TRAIN]
        status = "DONE" if train["n"] >= TARGET_HUMAN_TRAIN and not low else "TODO"
        r.add(status, "3-4", f"Human-labeled TRAINING tickets: {train['n']} / {TARGET_HUMAN_TRAIN}  {train['per_class']}"
              + (f"  (need more: {', '.join(low)})" if low and train['n'] >= 1 else ""),
              "label and import more tickets, especially the classes listed")
    if test is None:
        r.add("TODO", "5", "No human-labeled TEST set yet (data/holdout_human.csv missing)", "import labeled tickets (the importer builds the test set too)")
    else:
        low = [k for k, v in test["per_class"].items() if v < TARGET_PER_CLASS_TEST]
        status = "DONE" if test["n"] >= TARGET_HUMAN_TEST and not low else "TODO"
        r.add(status, "5", f"Human-labeled TEST tickets: {test['n']} / {TARGET_HUMAN_TEST}  {test['per_class']}"
              + (f"  (need more: {', '.join(low)})" if low else ""),
              "import more labeled tickets until each class has 10+ test tickets")

    # ---- Step 6: real use of the system
    export = DATA / "generated" / "ticket_training_export.jsonl"
    if not export.exists():
        r.add("TODO", "6", "No staff-decision export yet", "use the website for a while, then run: python export_training_data.py")
    else:
        rows = [json.loads(x) for x in export.read_text(encoding="utf-8").splitlines() if x.strip()]
        labeled = [x for x in rows if x.get("eligible_for_training")]
        agreed = [x for x in labeled if x.get("ai_agreed") is True]
        age_days = (time.time() - export.stat().st_mtime) / 86400
        text = f"Staff decisions exported: {len(labeled)} / {TARGET_STAFF_DECISIONS}  (AI agreed on {len(agreed)})"
        if age_days > 7:
            text += f"  [export is {age_days:.0f} days old: re-run export_training_data.py]"
        corrections = [x for x in labeled if x.get("ai_agreed") is False]
        status = "DONE" if len(labeled) >= TARGET_STAFF_DECISIONS and agreed and corrections else "TODO"
        r.add(status, "6", text, "create tickets in the website and press Correct / Incorrect on each (need both kinds)")

    # ---- Step 7: evaluation
    if a.run_gates:
        result = subprocess.run([sys.executable, str(AI / "evaluate_severity.py")], cwd=BACKEND, capture_output=True, text=True)
        lines = [l for l in result.stdout.splitlines() if l.startswith("[PASS]") or l.startswith("[FAIL]")]
        failed = [l for l in lines if l.startswith("[FAIL]")]
        human = [l for l in result.stdout.splitlines() if "Human hold-out" in l or "HUMAN-LABELED" in l]
        if lines and not failed:
            r.add("DONE", "7", f"Evaluation: all {len(lines)} gates pass")
        else:
            r.add("TODO", "7", f"Evaluation: {len(failed)} gate(s) failing: " + "; ".join(l[7:60] for l in failed[:3]),
                  "read the errors printed by: python ai/evaluate_severity.py, then fix labels or rules")
    else:
        r.add("WARN", "7", "Evaluation not run (add --run-gates)", "run: python ai/progress_check.py --run-gates")

    # ---- Step 8: AI security hardening
    sm = AI / "severity_model.py"
    tr = BACKEND / "ticket_routes.py"
    src = tr.read_text(encoding="utf-8", errors="ignore") if tr.exists() else ""
    r.add("DONE" if file_contains(sm, r"sha256") else "TODO", "8a", "Model file integrity check (SHA-256 verified before loading)",
          "restore ai/severity_model.py from the latest zip (hash check)")
    r.add("DONE" if file_contains(sm, r"MAX_TITLE_CHARS") else "TODO", "8b", "Input length cap before prediction",
          "restore ai/severity_model.py from the latest zip (input caps)")
    ai_routes = route_block(src, "/ai-assess") + route_block(src, "/ai-feedback")
    r.add("DONE" if re.search(r"limiter\.limit|@limiter", ai_routes) else "TODO", "8c", "Rate limit on AI assessment / feedback routes",
          "add a rate limit to /ai-assess and /ai-feedback (do it together with the app-wide limiter in your security phase; guide step 8)")

    # ---- Step 9: UI reach
    dash = "".join((FRONTEND / f).read_text(encoding="utf-8", errors="ignore") for f in ("script-dashboard.js", "support-dashboard.html") if (FRONTEND / f).exists())
    r.add("DONE" if re.search(r"aiPrediction|aiSeverity|ai-severity", dash) else "TODO", "9", "AI severity visible in the support dashboard ticket list",
          "show the AI severity in the support dashboard list (guide step 9)")

    # ---- Step 10: documentation
    docs = [AI / "README.md", AI / "TESTING_ASSESSMENT.md"]
    r.add("DONE" if all(d.exists() for d in docs) else "TODO", "10", "README and TESTING_ASSESSMENT present",
          "restore the AI docs")

    r.show()
    done = sum(1 for s, _, _ in r.lines if s == "DONE")
    print(f"Progress: {done} of {len(r.lines)} checks done.")
    if r.next_action:
        print(f"NEXT: {r.next_action}")
    else:
        print("Everything checked here is done. Final step: write up the results (guide step 10).")


if __name__ == "__main__":
    main()
