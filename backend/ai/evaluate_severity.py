"""
Independent evaluation of the severity AI.   Run from backend/:

    python ai/evaluate_severity.py

Reports (and gates on):
  1. Scenario-grouped cross-validation   - no scenario appears in both train and test
  2. Blind hold-out  (data/holdout_blind.csv) - never used for training or tuning
  3. Dev hold-out    (data/holdout_dev.csv)   - informational; fixes were made while looking at it
  4. Leakage check, Critical recall, false-Critical count, confidence/review usefulness

Exit code 1 if any release gate fails, so it can run in CI.
"""
from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")

BACKEND = Path(__file__).resolve().parents[1]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

import numpy as np
import pandas as pd
from sklearn.metrics import classification_report, confusion_matrix

from ai.dataset import DATA_DIR, LABELS, check_no_leakage, load_training_data
from ai.severity_model import finalize_prediction, predict_severity
from ai.train_severity_model import build_pipeline, grouped_oof

REPORT = Path(__file__).resolve().parent / "models" / "training_report.json"

GATES = {
    "grouped_cv_accuracy": 0.80,
    "blind_accuracy": 0.80,
    "blind_critical_recall": 0.90,
    "blind_false_critical": 0,
    "v2_accuracy": 0.80,
    "v2_within_one_level": 0.95,
    "v2_safety_recall": 1.0,
    "v2_lookalike_false_hazards": 0,
    "cv_review_error_catch": 0.60,
}
ORDER = {"Low": 0, "Medium": 1, "High": 2, "Critical": 3}

# Tickets labeled by a person and kept out of training. Starts gating at this size.
HUMAN_MIN_TICKETS = 30
HUMAN_GATES = {
    "human_accuracy": 0.70,
    "human_within_one_level": 0.90,
    "human_critical_recall": 0.80,   # only when the set holds at least 5 Critical tickets
}


def grouped_cv(train: pd.DataFrame) -> dict:
    cfg = json.loads(REPORT.read_text())["selectedConfig"] if REPORT.exists() else {"charNgrams": True, "C": 5}
    X, y, g = train["text"], train["label"], train["group"]
    pred, proba = grouped_oof(lambda: build_pipeline(cfg["charNgrams"], cfg["C"]), X, y, g, weights=train["weight"])
    conf = proba.max(axis=1)
    final = np.array([
        finalize_prediction(t, p, c, dict(zip(LABELS, row)))["severity"]
        for t, p, c, row in zip(X, pred, conf, proba)
    ])
    acc = float((final == y).mean())
    rec = float((final[y == "Critical"] == "Critical").mean())
    outs = [finalize_prediction(t, p, c, dict(zip(LABELS, row))) for t, p, c, row in zip(X, pred, conf, proba)]
    review = np.array([o["needsReview"] for o in outs])
    wrong = final != y.to_numpy()
    catch, false_flag, flagged = float(review[wrong].mean()), float(review[~wrong].mean()), float(review.mean())
    print(f"\n[1] Scenario-grouped 5-fold CV (ML + rules): accuracy {acc:.3f}, Critical recall {rec:.3f}"
          f"  ({len(train)} rows, {g.nunique()} scenarios)")
    print(f"    needsReview: flags {flagged:.0%} of tickets, catches {catch:.0%} of errors, "
          f"flags {false_flag:.0%} of correct predictions")
    return {"acc": acc, "recall": rec, "review_catch": catch}


def run_holdout(name: str, path: Path, train: pd.DataFrame, verbose: bool = True) -> dict:
    leaks = check_no_leakage(path, train)
    df = pd.read_csv(path, encoding="utf-8").fillna("")
    out = [predict_severity(r.title, r.description) for r in df.itertuples()]
    df["final"] = [o["severity"] for o in out]
    df["model_only"] = [o["modelSeverity"] for o in out]
    df["review"] = [o["needsReview"] for o in out]
    df["hazard"] = [o["safetyHazard"] for o in out]
    df["ok"] = df["final"] == df["expected"]

    crit = df[df["expected"] == "Critical"]
    false_crit = int(((df["final"] == "Critical") & (df["expected"] != "Critical")).sum())
    off = (df["final"].map(ORDER) - df["expected"].map(ORDER)).abs()
    res = {
        "n": int(len(df)),
        "n_critical": int(len(crit)),
        "acc": float(df["ok"].mean()),
        "recall": float(crit["ok"].mean()),
        "false_critical": false_crit,
        "within_one": float((off <= 1).mean()),
    }
    if "safety" in set(df["group"]):
        sf = df[df["group"] == "safety"]
        res["safety_recall"] = float((sf["hazard"] & sf["final"].isin(["High", "Critical"])).mean())
    if "lookalike" in set(df["group"]):
        res["lookalike_false_hazards"] = int(df[df["group"] == "lookalike"]["hazard"].sum())

    print(f"\n=== {name} (n={len(df)}) ===")
    print(f"accuracy {res['acc']:.3f} | model-only {(df['model_only'] == df['expected']).mean():.3f} | "
          f"Critical recall {res['recall']:.2f} ({int(crit['ok'].sum())}/{len(crit)}) | false Critical {false_crit} | "
          f"within one level {res['within_one']:.2f}")
    print(f"leakage check: {'OK, no hold-out text found in training data' if not leaks else 'LEAK: ' + str(leaks)}")
    if verbose:
        print("\nBy group:\n" + df.groupby("group")["ok"].agg(["mean", "count"]).round(2).to_string())
        cm = confusion_matrix(df["expected"], df["final"], labels=LABELS)
        print("\nConfusion (rows expected, cols predicted):\n" + pd.DataFrame(cm, index=LABELS, columns=LABELS).to_string())
        print("\n" + classification_report(df["expected"], df["final"], labels=LABELS, zero_division=0))
        if (~df["ok"]).any():
            print("Errors:\n" + df[~df["ok"]][["group", "title", "expected", "final", "review"]].to_string(index=False))
            print(f"\nneedsReview flagged on {df[~df['ok']]['review'].mean():.0%} of errors vs {df[df['ok']]['review'].mean():.0%} of correct predictions")
    res["leaks"] = len(leaks)
    return res


def real_staff_decisions(trained_on_feedback: bool) -> None:
    """Informational: how often does the CURRENT model agree with real staff decisions?"""
    from ai.dataset import load_feedback

    fb = load_feedback()
    if fb.empty:
        print("\n[4] Real staff decisions: none exported yet (run export_training_data.py).")
        return
    agree = 0
    for text, label in zip(fb["text"], fb["label"]):
        title, _, description = text.partition("\n")
        agree += predict_severity(title, description)["severity"] == label
    print(f"\n[4] Real staff decisions (informational): model agrees with {agree}/{len(fb)} = {agree / len(fb):.0%}")
    if trained_on_feedback:
        print("    The model was trained on these tickets, so this is NOT evidence of accuracy.")
    else:
        print("    Caveat: exports contain mostly OVERRIDES until staff use 'Confirm priority',")
        print("    so this figure understates true agreement.")


def main() -> None:
    include_feedback, include_human = False, True
    if REPORT.exists():
        options = json.loads(REPORT.read_text()).get("datasetOptions", {})
        include_feedback = options.get("includeFeedback", False)
        include_human = options.get("includeHuman", True)
    train = load_training_data(include_feedback=include_feedback, include_human=include_human)
    cv = grouped_cv(train)
    blind = run_holdout("BLIND hold-out (gated)", DATA_DIR / "holdout_blind.csv", train)
    v2 = run_holdout("BLIND v2: safety / credentials / look-alikes / manipulation (gated)",
                     DATA_DIR / "holdout_blind_v2.csv", train)
    dev = run_holdout("DEV hold-out (informational)", DATA_DIR / "holdout_dev.csv", train, verbose=False)

    # Tickets written by an AI generator but LABELED BY A PERSON, never trained on: the honest number.
    human = None
    human_path = DATA_DIR / "holdout_human.csv"
    if human_path.exists():
        human = run_holdout("HUMAN-LABELED hold-out (gated once it has >= %d tickets)" % HUMAN_MIN_TICKETS, human_path, train)
    else:
        print("\n[3] HUMAN-LABELED hold-out: none yet. Label tickets and run import_labeled_tickets.py (see AI_PHASE_GUIDE.md).")
    real_staff_decisions(include_feedback)

    results = {
        "grouped_cv_accuracy": cv["acc"],
        "blind_accuracy": blind["acc"],
        "blind_critical_recall": blind["recall"],
        "blind_false_critical": blind["false_critical"],
        "v2_accuracy": v2["acc"],
        "v2_within_one_level": v2["within_one"],
        "v2_safety_recall": v2["safety_recall"],
        "v2_lookalike_false_hazards": v2["lookalike_false_hazards"],
        "cv_review_error_catch": cv["review_catch"],
    }
    human_gated = human is not None and human["n"] >= HUMAN_MIN_TICKETS
    if human_gated:
        results["human_accuracy"] = human["acc"]
        results["human_within_one_level"] = human["within_one"]
        if human["n_critical"] >= 5:
            results["human_critical_recall"] = human["recall"]
    elif human is not None:
        print(f"\n(Human hold-out has {human['n']} tickets; it becomes a gate at {HUMAN_MIN_TICKETS}.)")

    print("\n=== RELEASE GATES ===")
    failed = (blind["leaks"] + v2["leaks"] + (human["leaks"] if human else 0)) > 0
    gates = dict(GATES)
    gates.update({k: v for k, v in HUMAN_GATES.items() if k in results})
    for k, need in gates.items():
        upper = k in ("blind_false_critical", "v2_lookalike_false_hazards")
        ok = results[k] <= need if upper else results[k] >= need
        failed |= not ok
        op = "<=" if upper else ">="
        print(f"[{'PASS' if ok else 'FAIL'}] {k}: {results[k]:.2f} (need {op} {need})")
    leaks = blind["leaks"] + v2["leaks"] + (human["leaks"] if human else 0)
    print(f"[{'PASS' if leaks == 0 else 'FAIL'}] no hold-out text in training data")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
