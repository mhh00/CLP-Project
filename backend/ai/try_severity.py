"""
Try your own scenarios against the severity AI.   Run from backend/:

    python ai/try_severity.py                       # interactive: type tickets, see predictions
    python ai/try_severity.py "Title" "Description" # one-off
    python ai/try_severity.py --csv my_tests.csv    # batch; columns: title,description[,expected]

In the CSV, `expected` is optional. If you add it (Low/Medium/High/Critical) you get an
accuracy score and a list of mismatches, which is how you build your own test set.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from ai.severity_model import predict_severity  # noqa: E402


def show(title: str, description: str) -> dict:
    r = predict_severity(title, description)
    print(f"\n  Suggested severity : {r['severity']}")
    print(f"  Model alone said   : {r['modelSeverity']}  (confidence {r['confidence']:.2f})")
    print(f"  Rule matched       : {r['ruleName'] or '-'}" + (f"  -> {r['ruleSeverity']}" if r['ruleSeverity'] else ""))
    if r.get("safetyHazard"):
        print("  PHYSICAL SAFETY HAZARD: tell the person to make themselves safe / contact facilities or emergency services")
    print(f"  Needs human review : {'YES' if r['needsReview'] else 'no'}"
          + ("  (too short / not English)" if r.get("lowInformation") else ""))
    return r


def interactive() -> None:
    print("Type a ticket. Leave the title empty to quit.\n")
    while True:
        title = input("Title: ").strip()
        if not title:
            return
        description = input("Description: ").strip()
        show(title, description)
        print()


def batch(path: str) -> None:
    import pandas as pd

    df = pd.read_csv(path, encoding="utf-8-sig").fillna("")
    df["suggested"] = [predict_severity(r.title, r.description)["severity"] for r in df.itertuples()]
    pd.set_option("display.width", 200, "display.max_colwidth", 60)
    print(df.drop(columns=["description"]).to_string(index=False))
    if "expected" in df.columns and df["expected"].astype(bool).any():
        scored = df[df["expected"] != ""]
        ok = scored["suggested"] == scored["expected"]
        print(f"\nAccuracy vs your expected labels: {ok.mean():.0%} ({int(ok.sum())}/{len(scored)})")
        crit = scored[scored["expected"] == "Critical"]
        if len(crit):
            print(f"Critical recall: {(crit['suggested'] == 'Critical').mean():.0%}")
        if (~ok).any():
            print("\nMismatches:")
            print(scored[~ok][["title", "expected", "suggested"]].to_string(index=False))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("title", nargs="?")
    ap.add_argument("description", nargs="?", default="")
    ap.add_argument("--csv")
    a = ap.parse_args()
    if a.csv:
        batch(a.csv)
    elif a.title:
        show(a.title, a.description)
    else:
        interactive()
