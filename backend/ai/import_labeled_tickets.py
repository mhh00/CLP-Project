"""
Turn tickets that YOU labeled into training data and an independent test set.

    python ai/import_labeled_tickets.py --input labeled_batch1.csv [--input labeled_batch2.csv ...]
    python ai/import_labeled_tickets.py --input labeled.csv --dry-run      # check only, write nothing

Input CSV columns (any order, any capitalisation):
    title, description, label                       required  (label: Low / Medium / High / Critical)
    scenario                                        optional  (tickets about the same situation share a value)
    label2                                          optional  (a SECOND person's label; enables the agreement score)
    notes                                           optional  (ignored)

What it does
  1. Rejects rows with a missing/invalid label (you fix them; nothing is guessed).
  2. Removes exact duplicates and NEAR duplicates (>= 0.85 similar) of tickets already used anywhere:
     near-copies on both sides of a split are what made the original 95% accuracy look better than it was.
  3. If label2 is present: reports Cohen's kappa, keeps only rows both people agree on, and writes the
     rest to data/labeling_disagreements.csv for you to settle.
  4. Splits ~70% training / ~30% test by a stable hash, so importing again later never moves a ticket
     from the test set into training.
  5. Writes data/human_train.csv (trained on, weight 2) and data/holdout_human.csv (never trained on).
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import cohen_kappa_score

from ai.dataset import DATA_DIR, HUMAN_TRAIN_PATH, LABELS, combine_ticket_text, load_training_data

HOLDOUT_PATH = DATA_DIR / "holdout_human.csv"
DISAGREE_PATH = DATA_DIR / "labeling_disagreements.csv"
NEAR_DUPLICATE = 0.85
MIN_PER_CLASS_TEST = 10


def norm_label(value) -> str:
    return str(value or "").strip().title()


def load_inputs(paths: list[Path]) -> pd.DataFrame:
    frames = []
    for path in paths:
        df = pd.read_csv(path, encoding="utf-8-sig", dtype=str).fillna("")
        df.columns = [c.strip().lower() for c in df.columns]
        if "my_label" in df.columns and "label" not in df.columns:
            df = df.rename(columns={"my_label": "label"})
        for needed in ("title", "description", "label"):
            if needed not in df.columns:
                sys.exit(f"{path}: missing required column '{needed}' (found: {', '.join(df.columns)})")
        for optional in ("scenario", "label2"):
            if optional not in df.columns:
                df[optional] = ""
        df["source_file"] = path.name
        df["row"] = range(2, len(df) + 2)           # spreadsheet row number (header is row 1)
        frames.append(df[["title", "description", "label", "label2", "scenario", "source_file", "row"]])
    out = pd.concat(frames, ignore_index=True)
    for c in ("title", "description", "scenario"):
        out[c] = out[c].str.strip()
    out["label"] = out["label"].map(norm_label)
    out["label2"] = out["label2"].map(norm_label)
    return out


def bucket(key: str) -> float:
    """Stable 0..1 value for a ticket (or scenario), used to pick its side of the split."""
    return int(hashlib.sha1(key.encode("utf-8"), usedforsecurity=False).hexdigest()[:8], 16) / 0xFFFFFFFF


def known_texts() -> list[str]:
    """Every ticket text already used anywhere (training, feedback, every hold-out)."""
    texts = list(load_training_data(include_feedback=True)["text"])
    for name in ("holdout_blind.csv", "holdout_blind_v2.csv", "holdout_dev.csv", "holdout_human.csv"):
        path = DATA_DIR / name
        if path.exists():
            h = pd.read_csv(path).fillna("")
            texts += [combine_ticket_text(t, d) for t, d in zip(h["title"], h["description"])]
    return texts


def drop_near_duplicates(df: pd.DataFrame, known: list[str]) -> tuple[pd.DataFrame, list[str]]:
    """Drop rows that are >= NEAR_DUPLICATE similar to known data or to an earlier row of this batch."""
    if df.empty:
        return df, []
    texts = list(df["text"])
    vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True).fit(known + texts)
    new = vec.transform(texts)
    keep, notes = [], []
    if known:
        sim_known = (new @ vec.transform(known).T).max(axis=1).toarray().ravel()
    else:
        sim_known = [0.0] * len(texts)
    for i, text in enumerate(texts):
        if sim_known[i] >= NEAR_DUPLICATE:
            notes.append(f"row {df.iloc[i]['row']} ({df.iloc[i]['source_file']}): near-copy of an existing ticket: {df.iloc[i]['title'][:50]!r}")
            continue
        earlier = [j for j in keep]
        if earlier and (new[i] @ new[earlier].T).max() >= NEAR_DUPLICATE:
            notes.append(f"row {df.iloc[i]['row']} ({df.iloc[i]['source_file']}): near-copy of another ticket in this import: {df.iloc[i]['title'][:50]!r}")
            continue
        keep.append(i)
    return df.iloc[keep].copy(), notes


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", "-i", type=Path, action="append", required=True)
    ap.add_argument("--test-fraction", type=float, default=0.30)
    ap.add_argument("--dry-run", action="store_true", help="check and report only; write nothing")
    ap.add_argument("--skip-invalid", action="store_true", help="drop rows with bad labels instead of stopping")
    ap.add_argument("--update-labels", action="store_true",
                    help="when a ticket was imported before and its label in the sheet changed, update it in place "
                         "(it stays on the same side of the train/test split)")
    a = ap.parse_args()

    df = load_inputs(a.input)
    print(f"Read {len(df)} rows from {len(a.input)} file(s).")

    # ---- 1. validate
    empty = df[(df["title"] == "") & (df["description"] == "")]
    df = df.drop(empty.index)
    bad = df[~df["label"].isin(LABELS)]
    if len(empty):
        print(f"  skipped {len(empty)} empty rows")
    if len(bad):
        print(f"\nINVALID or missing labels in {len(bad)} rows (must be one of {', '.join(LABELS)}):")
        for r in bad.head(15).itertuples():
            print(f"  {r.source_file} row {r.row}: label={r.label!r}  | {r.title[:50]}")
        if not a.skip_invalid:
            sys.exit("\nFix those rows (or use --skip-invalid) and run again. Nothing was written.")
        df = df.drop(bad.index)

    # ---- 2. second labeler
    if (df["label2"] != "").any():
        both = df[df["label2"].isin(LABELS)]
        kappa = cohen_kappa_score(both["label"], both["label2"], labels=LABELS)
        agree = (both["label"] == both["label2"]).mean()
        meaning = ("poor: the rubric is being read differently; fix LABELING_GUIDE.md first" if kappa < 0.4 else
                   "moderate: acceptable, review the disagreements" if kappa < 0.6 else
                   "good" if kappa < 0.8 else "excellent")
        print(f"\nTwo labelers on {len(both)} tickets: agreement {agree:.0%}, Cohen's kappa {kappa:.2f} ({meaning})")
        disagree = both[both["label"] != both["label2"]]
        if len(disagree):
            if not a.dry_run:
                disagree.to_csv(DISAGREE_PATH, index=False)
            print(f"  {len(disagree)} disagreements {'(would be) ' if a.dry_run else ''}written to {DISAGREE_PATH.name}: decide each one, then re-import.")
        df = df[(df["label2"] == "") | (df["label"] == df["label2"])]

    # ---- 3. duplicates
    df["text"] = [combine_ticket_text(t, d) for t, d in zip(df["title"], df["description"])]
    df = df[df["text"].str.len() > 0]
    before = len(df)
    df = df.drop_duplicates("text")
    if before - len(df):
        print(f"  removed {before - len(df)} exact duplicates inside the import")

    existing_train = pd.read_csv(HUMAN_TRAIN_PATH).fillna("") if HUMAN_TRAIN_PATH.exists() else pd.DataFrame(columns=["scenario", "title", "description", "label"])
    existing_test = pd.read_csv(HOLDOUT_PATH).fillna("") if HOLDOUT_PATH.exists() else pd.DataFrame(columns=["group", "title", "description", "expected"])
    already = {combine_ticket_text(t, d) for t, d in zip(existing_train["title"], existing_train["description"])}
    already |= {combine_ticket_text(t, d) for t, d in zip(existing_test["title"], existing_test["description"])}
    seen_before = df["text"].isin(already)
    relabeled = 0
    if seen_before.any():
        if a.update_labels:
            new_label = dict(zip(df["text"], df["label"]))
            for frame, col in ((existing_train, "label"), (existing_test, "expected")):
                texts = [combine_ticket_text(t, d) for t, d in zip(frame["title"], frame["description"])]
                for i, text in enumerate(texts):
                    if text in new_label and frame.at[i, col] != new_label[text]:
                        frame.at[i, col] = new_label[text]
                        relabeled += 1
            print(f"  {int(seen_before.sum())} tickets were already imported; {relabeled} had a changed label and were updated")
        else:
            print(f"  {int(seen_before.sum())} tickets were already imported earlier (skipped; use --update-labels to apply label changes)")
    df = df[~seen_before]

    known = known_texts()      # includes exact copies: those are dropped too
    df, notes = drop_near_duplicates(df, known)
    if notes:
        print(f"\nDropped {len(notes)} near-duplicates (they would leak between training and test):")
        for n in notes[:10]:
            print("  " + n)
        if len(notes) > 10:
            print(f"  ... and {len(notes) - 10} more")

    # ---- 4. stable split
    key = [s if s else t for s, t in zip(df["scenario"], df["text"])]
    df["is_test"] = pd.Series([bucket(k) < a.test_fraction for k in key], index=df.index, dtype=bool)
    new_train, new_test = df[~df["is_test"]], df[df["is_test"]]

    train_out = pd.concat([existing_train, new_train.assign(scenario=new_train["scenario"])[["scenario", "title", "description", "label"]]], ignore_index=True)
    test_new = new_test[["scenario", "title", "description", "label"]].rename(columns={"scenario": "group", "label": "expected"})
    test_new["group"] = test_new["group"].replace("", "human")
    test_out = pd.concat([existing_test, test_new], ignore_index=True)

    print(f"\nNew this import: {len(new_train)} training, {len(new_test)} test")
    print(f"TOTAL human-labeled: {len(train_out)} training, {len(test_out)} test")
    for name, frame, col in (("training", train_out, "label"), ("test", test_out, "expected")):
        counts = frame[col].value_counts().reindex(LABELS).fillna(0).astype(int)
        print(f"  {name:8} " + "  ".join(f"{k}={v}" for k, v in counts.items()))

    warnings = []
    test_counts = test_out["expected"].value_counts().reindex(LABELS).fillna(0).astype(int)
    for label, count in test_counts.items():
        if count < MIN_PER_CLASS_TEST:
            warnings.append(f"only {count} {label} tickets in the test set (aim for {MIN_PER_CLASS_TEST}+): label/import more {label} tickets")
    if len(test_out) < 30:
        warnings.append(f"test set has {len(test_out)} tickets; it only becomes a release gate at 30, and 100+ is a trustworthy size")
    for w in warnings:
        print("  NOTE: " + w)

    if a.dry_run:
        print("\nDry run: nothing written.")
        return

    train_out.to_csv(HUMAN_TRAIN_PATH, index=False, encoding="utf-8")
    test_out.to_csv(HOLDOUT_PATH, index=False, encoding="utf-8")
    print(f"\nWrote {HUMAN_TRAIN_PATH.name} and {HOLDOUT_PATH.name} in {DATA_DIR}")
    print("Next: python ai/train_severity_model.py   then   python ai/evaluate_severity.py")


if __name__ == "__main__":
    main()
