from __future__ import annotations

"""
Train the severity model.   Run from backend/:   python ai/train_severity_model.py

* Data comes from ai/dataset.py (original set with rubric-corrected labels + curated tickets).
* Model selection uses SCENARIO-GROUPED cross-validation only, so paraphrases of one
  scenario never sit in both train and validation folds.
* The hold-out files (holdout_tests.csv, holdout_blind.csv) are never read here.
"""

import argparse
import hashlib
import json
import os
import sys
from itertools import product
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import FeatureUnion, Pipeline

from ai.dataset import LABELS, load_training_data
from ai.severity_model import MODEL_VERSION, finalize_prediction
from ai.severity_rubric import RUBRIC_VERSION, SEVERITY_RUBRIC

MODEL_DIR = Path(__file__).resolve().parent / "models"
MODEL_PATH = MODEL_DIR / "severity_model.joblib"
REPORT_PATH = MODEL_DIR / "training_report.json"
SEED = 42


def build_pipeline(use_char: bool, C: float) -> Pipeline:
    word = TfidfVectorizer(lowercase=False, ngram_range=(1, 2), min_df=2, sublinear_tf=True, max_features=30000)
    if use_char:
        features = FeatureUnion([
            ("word", word),
            ("char", TfidfVectorizer(lowercase=False, analyzer="char_wb", ngram_range=(3, 5), min_df=2,
                                     sublinear_tf=True, max_features=40000)),
        ])
    else:
        features = word
    return Pipeline([
        ("tfidf", features),
        ("classifier", LogisticRegression(C=C, max_iter=3000, class_weight="balanced", random_state=SEED)),
    ])


def grouped_oof(pipe_factory, X, y, groups, n_splits=5, seed=SEED, weights=None):
    """Out-of-fold predictions/probabilities with scenario-grouped folds."""
    cv = StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=seed)
    pred = np.empty(len(y), dtype=object)
    proba = np.zeros((len(y), len(LABELS)))
    for tr, te in cv.split(X, y, groups):
        fit_args = {} if weights is None else {"classifier__sample_weight": weights.iloc[tr].to_numpy()}
        m = pipe_factory().fit(X.iloc[tr], y.iloc[tr], **fit_args)
        pred[te] = m.predict(X.iloc[te])
        p = m.predict_proba(X.iloc[te])
        for j, c in enumerate(m.classes_):
            proba[te, LABELS.index(c)] = p[:, j]
    return pred, proba


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-human", action="store_true",
                        help="leave out data/human_train.csv (use while you are still settling the labeling policy)")
    parser.add_argument("--include-feedback", action="store_true",
                        help="also train on staff-labelled tickets from ai/data/generated/*.jsonl")
    parser.add_argument("--fast", action="store_true",
                        help="skip the hyper-parameter search (used by Docker builds)")
    args = parser.parse_args()

    data = load_training_data(include_feedback=args.include_feedback, include_human=not args.no_human)
    X, y, groups, weights = data["text"], data["label"], data["group"], data["weight"]

    counts = y.value_counts().to_dict()
    print("\n=== TRAINING DATA ===")
    print(f"rows={len(data)}  scenarios={groups.nunique()}  classes={counts}")

    print("\n=== MODEL SELECTION (scenario-grouped 5-fold CV, 3 seeds) ===")
    results = []
    grid = [(True, 5)] if args.fast else list(product([False, True], [1, 5, 20, 60]))
    for use_char, C in grid:
        f1s = []
        for seed in (1, 2, 3):
            pred, _ = grouped_oof(lambda: build_pipeline(use_char, C), X, y, groups, seed=seed, weights=weights)
            f1s.append(f1_score(y, pred, labels=LABELS, average="macro", zero_division=0))
        results.append((float(np.mean(f1s)), use_char, C))
        print(f"  char_ngrams={use_char!s:5}  C={C:<3}  macroF1={np.mean(f1s):.3f}")
    best_f1, use_char, C = max(results)
    print(f"-> selected char_ngrams={use_char}, C={C} (macroF1 {best_f1:.3f})")

    pred, proba = grouped_oof(lambda: build_pipeline(use_char, C), X, y, groups, seed=SEED, weights=weights)
    conf = proba.max(axis=1)
    combined = np.array([
        finalize_prediction(t, p, c, dict(zip(LABELS, row)))["severity"]
        for t, p, c, row in zip(X, pred, conf, proba)
    ])

    def summary(p):
        crit = (y == "Critical")
        return {
            "accuracy": float(accuracy_score(y, p)),
            "macroF1": float(f1_score(y, p, labels=LABELS, average="macro", zero_division=0)),
            "criticalRecall": float((np.asarray(p)[crit] == "Critical").mean()),
        }

    ml_only, with_rules = summary(pred), summary(combined)

    fb_mask = (data["source"] == "feedback").to_numpy()
    if fb_mask.any():
        fb_acc = float((combined[fb_mask] == y.to_numpy()[fb_mask]).mean())
        print(f"Out-of-fold agreement with staff labels (rows the model never trained on in that fold): "
              f"{fb_acc:.0%} of {int(fb_mask.sum())}")
    print("\n=== GROUPED CV ESTIMATE (never saw the scenario during training) ===")
    print(f"ML only    : {ml_only}")
    print(f"ML + rules : {with_rules}")
    print(classification_report(y, combined, labels=LABELS, zero_division=0))

    correct = (pred == y.to_numpy())
    print(f"mean confidence correct={conf[correct].mean():.2f} wrong={conf[~correct].mean():.2f}")
    thresholds = {}
    for t in (0.35, 0.40, 0.45, 0.50, 0.55, 0.60, 0.70):
        keep = conf >= t
        thresholds[str(t)] = {
            "coverage": float(keep.mean()),
            "accuracyAbove": float(correct[keep].mean()) if keep.any() else None,
        }
        print(f"  conf >= {t:.2f}: coverage {keep.mean():.2f}, accuracy {correct[keep].mean() if keep.any() else float('nan'):.2f}")

    model = build_pipeline(use_char, C).fit(X, y, classifier__sample_weight=weights.to_numpy())
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    # Write to a temp file, then rename: another process can never read a half-written model.
    tmp_model = MODEL_PATH.with_name(f"{MODEL_PATH.name}.{os.getpid()}.tmp")
    joblib.dump(model, tmp_model)
    os.replace(tmp_model, MODEL_PATH)
    # SHA-256 of the model, checked by severity_model.get_model() before the file is unpickled.
    tmp_hash = MODEL_PATH.with_name(f"{MODEL_PATH.name}.sha256.{os.getpid()}.tmp")
    tmp_hash.write_text(hashlib.sha256(MODEL_PATH.read_bytes()).hexdigest(), encoding="utf-8")
    os.replace(tmp_hash, MODEL_PATH.with_name(MODEL_PATH.name + ".sha256"))

    report = {
        "modelVersion": MODEL_VERSION,
        "riskRulesVersion": RUBRIC_VERSION,
        "datasetOptions": {"includeFeedback": bool(args.include_feedback), "includeHuman": not args.no_human},
        "dataset": {
            "rows": int(len(data)),
            "scenarios": int(groups.nunique()),
            "classCounts": {k: int(v) for k, v in counts.items()},
            "sources": {k: int(v) for k, v in data["source"].value_counts().items()},
        },
        "selectedConfig": {"charNgrams": bool(use_char), "C": C, "cvMacroF1": best_f1},
        "groupedCrossValidation": {
            "method": "StratifiedGroupKFold(5), folds split by scenario",
            "mlOnly": ml_only,
            "mlPlusRules": with_rules,
            "classificationReport": classification_report(y, combined, labels=LABELS, output_dict=True, zero_division=0),
            "confusionMatrix": confusion_matrix(y, combined, labels=LABELS).tolist(),
            "confidenceThresholds": thresholds,
            "meanConfidenceCorrect": float(conf[correct].mean()),
            "meanConfidenceWrong": float(conf[~correct].mean()),
        },
        "severityRubric": SEVERITY_RUBRIC,
        "trainingNotes": [
            "Scenario-grouped CV is the headline estimate; the old random 80/20 split leaked paraphrases (95% -> ~73% when grouped).",
            "Original dataset labels were corrected to the project rubric via data/label_overrides.csv (availability failures are not Critical).",
            "Curated tickets are hand-written, one scenario each, with title + description like real submissions.",
            "Hold-out files are never used for training or model selection.",
            "Rules are safety floors for Critical/High; they are skipped when the ticket says nothing happened.",
            "Staff-labelled feedback can be added with --include-feedback and is weighted 3x the baseline examples.",
            "All numbers describe this data only and are not a guarantee of production accuracy.",
        ],
    }
    tmp_report = REPORT_PATH.with_name(f"{REPORT_PATH.name}.{os.getpid()}.tmp")
    tmp_report.write_text(json.dumps(report, indent=2), encoding="utf-8")
    os.replace(tmp_report, REPORT_PATH)
    print(f"\nModel saved to:  {MODEL_PATH}\nReport saved to: {REPORT_PATH}")


if __name__ == "__main__":
    main()
