"""
How is the AI doing against REAL staff decisions?   Run from backend/:

    python export_training_data.py          # refresh the JSONL from the database
    python ai/feedback_report.py            # read it (offline, no database needed)
    python ai/feedback_report.py --file other.jsonl --json summary.json

Reads the file written by export_training_data.py. Every record is one ticket with
the AI's severity and the severity a support agent/administrator finally set or
confirmed.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from ai.dataset import FEEDBACK_PATH  # noqa: E402
from ai.severity_model import REVIEW_CONFIDENCE_THRESHOLD  # noqa: E402

LABELS = ["Low", "Medium", "High", "Critical"]
ORDER = {l: i for i, l in enumerate(LABELS)}


def load(path: Path) -> list[dict]:
    rows = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        ai, label = (r.get("ai") or {}).get("priority"), r.get("label")
        if ai in ORDER and label in ORDER:
            history = (r.get("agent_feedback") or {}).get("priority_history") or []
            decision = r.get("decision") or (history[-1].get("decision") if history else None) or "changed"
            rows.append({
                "ticket": r.get("ticket_number"), "title": r.get("title", ""),
                "ai": ai, "staff": label, "conf": (r.get("ai") or {}).get("confidence"),
                "decision": decision,
            })
    return rows


def build_summary(rows: list[dict]) -> dict:
    n = len(rows)
    agreed = [r for r in rows if r["ai"] == r["staff"]]
    higher = [r for r in rows if ORDER[r["staff"]] > ORDER[r["ai"]]]
    lower = [r for r in rows if ORDER[r["staff"]] < ORDER[r["ai"]]]
    serious_miss = [r for r in higher if r["staff"] in ("High", "Critical")]
    decisions = Counter(r["decision"] for r in rows)
    flagged = [r for r in rows if r["conf"] is not None and r["conf"] < REVIEW_CONFIDENCE_THRESHOLD]
    wrong = [r for r in rows if r["ai"] != r["staff"]]
    return {
        "tickets": n,
        "confirmed": decisions.get("confirmed", 0),
        "incorrect": decisions.get("incorrect", 0),
        "changed": decisions.get("changed", 0),
        "agreement": len(agreed) / n if n else None,
        "under_triaged": len(higher),
        "over_triaged": len(lower),
        "serious_misses": [(r["ticket"], r["title"], r["ai"], r["staff"], r["conf"]) for r in serious_miss],
        "review_flag_catches": (sum(1 for r in wrong if r in flagged) / len(wrong)) if wrong else None,
        "review_flag_rate": len(flagged) / n if n else None,
        "confusion": {a: {s: sum(1 for r in rows if r["ai"] == a and r["staff"] == s) for s in LABELS} for a in LABELS},
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", type=Path, default=FEEDBACK_PATH)
    ap.add_argument("--json", type=Path, help="also write the summary as JSON")
    a = ap.parse_args()

    if not a.file.exists():
        sys.exit(f"{a.file} not found. Run: python export_training_data.py")
    rows = load(a.file)
    if not rows:
        sys.exit("No labelled tickets yet. Staff must change or confirm a ticket's priority first.")

    s = build_summary(rows)
    n = s["tickets"]
    print(f"\n=== AI vs STAFF DECISIONS ({n} tickets) ===")
    print(f"Staff confirmed the AI priority : {s['confirmed']}")
    print(f"Staff marked AI incorrect       : {s['incorrect']}")
    print(f"Other manual priority changes  : {s['changed']}")
    print(f"Agreement (AI == staff)         : {s['agreement']:.0%}")
    print(f"AI too LOW  (under-triage)      : {s['under_triaged']}   <- the dangerous direction")
    print(f"AI too HIGH (over-triage)       : {s['over_triaged']}   <- wastes staff time")

    if s["confirmed"] == 0 and s["incorrect"] > 0:
        print("\nWARNING: no correct confirmations recorded. All labelled tickets are AI corrections,")
        print("so the agreement figure may be understated. Use the Correct button when the AI is right.")
    elif s["confirmed"] < 0.3 * n:
        print("\nNote: relatively few Correct confirmations are recorded, so agreement may still be understated.")

    print("\nConfusion (rows = AI said, columns = staff decided):")
    print("          " + "".join(f"{l:>10}" for l in LABELS))
    for ai in LABELS:
        print(f"{ai:>10}" + "".join(f"{s['confusion'][ai][st]:>10}" for st in LABELS))

    if s["serious_misses"]:
        print("\nSerious misses (staff rated High/Critical, AI rated lower):")
        for t, title, ai, st, c in s["serious_misses"]:
            print(f"  {t}  AI {ai} ({c:.0%}) -> staff {st}  | {title}" if c is not None else f"  {t}  AI {ai} -> staff {st} | {title}")

    if s["review_flag_catches"] is not None:
        print(f"\nReview flag (confidence < {REVIEW_CONFIDENCE_THRESHOLD}): flags {s['review_flag_rate']:.0%} of tickets "
              f"and would have caught {s['review_flag_catches']:.0%} of the AI's mistakes.")
        print("Mistakes made with HIGH confidence are the real risk: the flag cannot see them.")

    if a.json:
        a.json.write_text(json.dumps(s, indent=2, default=str), encoding="utf-8")
        print(f"\nSummary written to {a.json}")


if __name__ == "__main__":
    main()
