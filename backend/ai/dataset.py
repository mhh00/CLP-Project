from __future__ import annotations

"""
Shared dataset loading for training AND evaluation, so both always agree.

Sources
  * data/issues.csv + data/sample_utterances.csv  - original synthetic set
      (400 rows = 101 scenarios x 4 paraphrases). Labels corrected through
      data/label_overrides.csv so they follow the project rubric.
  * data/curated_tickets.csv                       - hand-written, one scenario each.

Every row has a `group` (scenario). Paraphrases of one scenario share a group,
so grouped cross-validation never puts a scenario in both train and test.
"""

import re
import sys
from pathlib import Path

import pandas as pd

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from ai.severity_model import clean_text, combine_ticket_text  # noqa: E402

DATA_DIR = Path(__file__).resolve().parent / "data"
LABELS = ["Low", "Medium", "High", "Critical"]


def scenario_key(text: str) -> str:
    """Scenario name of an original-dataset row (the topic phrase of its first sentence)."""
    t = re.sub(
        r"^(i noticed an issue involving|i[’']m reporting a problem with|please investigate the|the)\s*",
        "", str(text).strip().lower(),
    )
    t = re.split(r"\.", t)[0]
    return re.sub(r" problem( started today)?$", "", t).strip()


def load_original() -> pd.DataFrame:
    issues = pd.read_csv(DATA_DIR / "issues.csv", usecols=["id", "issue_priority"])
    utt = pd.read_csv(DATA_DIR / "sample_utterances.csv", usecols=["issueid", "author_role", "actionbody"])
    utt = utt[utt["author_role"].fillna("").str.lower().eq("reporter")]
    d = utt.merge(issues, left_on="issueid", right_on="id")
    d["group"] = "orig-" + d["actionbody"].map(scenario_key)
    d["label"] = d["issue_priority"].str.strip().str.title()

    ov = pd.read_csv(DATA_DIR / "label_overrides.csv")
    mapping = {("orig-" + r.scenario, r.old_label): r.new_label for r in ov.itertuples()}
    d["label"] = [mapping.get((g, l), l) for g, l in zip(d["group"], d["label"])]

    d["text"] = d["actionbody"].map(clean_text)
    d["source"] = "original"
    return d[["text", "label", "group", "source"]]


def load_curated() -> pd.DataFrame:
    c = pd.read_csv(DATA_DIR / "curated_tickets.csv").fillna("")
    c["text"] = [combine_ticket_text(t, d) for t, d in zip(c["title"], c["description"])]
    c["group"] = c["scenario_id"]
    c["source"] = "curated"
    return c[["text", "label", "group", "source"]]


FEEDBACK_PATH = DATA_DIR / "generated" / "ticket_training_export.jsonl"
FEEDBACK_WEIGHT = 3.0   # a staff decision outranks a hand-written example


def load_feedback(path: Path = FEEDBACK_PATH) -> pd.DataFrame:
    """
    Staff-labelled tickets exported by export_training_data.py.

    The label is the final priority a support agent/administrator set or confirmed.
    Agent comments are deliberately NOT part of the text (they are written after the
    decision and would leak the answer).
    """
    import json

    columns = ["text", "label", "group", "source", "weight"]
    if not Path(path).exists():
        return pd.DataFrame(columns=columns)

    rows = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        label = r.get("label")
        if not r.get("eligible_for_training") or label not in LABELS:
            continue
        text = combine_ticket_text(r.get("title", ""), r.get("description", ""))
        if text:
            rows.append((text, label, "fb-" + str(r.get("ticket_number")), "feedback", FEEDBACK_WEIGHT))
    return pd.DataFrame(rows, columns=columns)


HUMAN_TRAIN_PATH = DATA_DIR / "human_train.csv"
HUMAN_WEIGHT = 2.0   # a person's label on a realistic ticket outranks a template-style example


def load_human_train(path: Path = HUMAN_TRAIN_PATH) -> pd.DataFrame:
    """
    Tickets written by an AI generator (or anyone) and LABELED BY A PERSON.
    Created by import_labeled_tickets.py. The test half of the same import goes to
    holdout_human.csv and is never trained on.
    """
    columns = ["text", "label", "group", "source", "weight"]
    if not Path(path).exists():
        return pd.DataFrame(columns=columns)

    h = pd.read_csv(path, encoding="utf-8").fillna("")
    h["label"] = h["label"].astype(str).str.strip().str.title()
    h["text"] = [combine_ticket_text(t, d) for t, d in zip(h["title"], h["description"])]
    scenario = h["scenario"] if "scenario" in h.columns else pd.Series([""] * len(h))
    h["group"] = [("human-" + s) if s else f"human-row-{i}" for i, s in enumerate(scenario)]
    h["source"] = "human"
    h["weight"] = HUMAN_WEIGHT
    h = h[(h["text"].str.len() > 0) & h["label"].isin(LABELS)]
    return h[columns]


def load_training_data(include_feedback: bool = False, include_human: bool = True) -> pd.DataFrame:
    parts = [load_original(), load_curated()]
    for part in parts:
        part["weight"] = 1.0
    if include_human:
        parts.append(load_human_train())
    if include_feedback:
        parts.append(load_feedback())
    data = pd.concat(parts, ignore_index=True)
    data = data[data["text"].str.len() > 0]
    return data[data["label"].isin(LABELS)].reset_index(drop=True)


def check_no_leakage(holdout_csv: Path, training: pd.DataFrame) -> list[str]:
    """Return titles of hold-out tickets whose text also appears in training data."""
    h = pd.read_csv(holdout_csv).fillna("")
    seen = set(training["text"])
    return [t for t, d in zip(h["title"], h["description"]) if combine_ticket_text(t, d) in seen]
