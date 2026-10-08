# AI Severity Model

The helpdesk suggests a ticket severity (Low / Medium / High / Critical) when a ticket is created.
The suggestion is stored in `ai_predictions`; the user-selected priority is **never** overwritten.

## How it works
1. **ML model** - TF-IDF (word + character n-grams) + Logistic Regression, input = title + description.
2. **Rubric rules** (`severity_rubric.py`) - safety floors for Critical/High security incidents and
   service outages. Rules never lower a Critical/High floor. They are skipped when the ticket says
   nothing happened ("false positive", "no data was exposed") and weak keyword rules are skipped for
   training/awareness wording.
3. **Rubric consistency** - Critical means *security compromise* (a normal outage is High). The model
   alone cannot return Critical without security evidence.
4. **Physical safety** - fire, smoke, burning smell, sparks, electric shock, swollen batteries and
   water near equipment get a High floor, `safetyHazard: true` and a forced review. Phrases such as
   "firewall", "fire drill", "smoke test" or "burn a DVD" are ignored. The project rubric has no
   safety level; if life-safety should outrank everything, set `SAFETY_FLOOR = "Critical"` in
   `severity_rubric.py`.
5. **needsReview** - set when confidence < 0.50, rules and model disagree, or the text is too short /
   not English.

## Data (all committed, small)
| File | Purpose |
|---|---|
| `data/issues.csv` + `data/sample_utterances.csv` | Original synthetic set: 400 rows = 101 scenarios x 4 paraphrases |
| `data/label_overrides.csv` | Rubric corrections to the original labels, with a reason for each |
| `data/curated_tickets.csv` | 163 hand-written tickets, one scenario each |
| `data/holdout_blind.csv` | 65 tickets never used for training/tuning (gated) |
| `data/holdout_blind_v2.csv` | 51 probes: physical hazards, credential theft, look-alikes, manipulation (gated) |
| `data/holdout_dev.csv` | 49 tickets used while developing the rules (informational) |

The README previously said the data was the Kaggle "Customer Support Ticket Dataset". The code
never used it; the data above is what is actually trained on.

## Commands (run from `backend/`)
```
python ai/train_severity_model.py          # full model search, writes model + training_report.json
python ai/train_severity_model.py --fast   # no search (used by the Docker build)
python ai/evaluate_severity.py             # grouped CV + hold-outs + release gates
python ai/try_severity.py                  # type your own scenarios (or --csv file.csv)
python -m unittest ai.test_severity_pipeline -v
python ai/e2e_smoke_test.py                # real app, throw-away database
node ai/test_ai_panel.js                   # AI panel + confirm button logic
python ai/test_severity_rules.py
```
Retrain after installing/upgrading scikit-learn: a pickled model is tied to the library version.
The Docker image trains its own model at build time.

## Limitations
Numbers describe this data only. Hold-out sets are small and were written by the same author as the
training data. English only. See `TESTING_ASSESSMENT.md`.

## Feedback loop (staff decisions make the AI better)

The AI sets a ticket's initial priority. Staff then either **change** it or press
**Confirm priority is correct** in the AI Severity Assessment panel. Both are recorded in
`ticket_history` ("Priority Changed" / "Priority Confirmed") and in the audit log
("AI override: Yes/No", "AI agreed: Yes/No").

Why confirmation matters: if only changes were recorded, every exported ticket would be a
disagreement, so agreement could never be measured and the model would be trained only on
its own mistakes.

Weekly routine (from `backend/`):
```
python export_training_data.py            # database -> ai/data/generated/ticket_training_export.jsonl
python ai/feedback_report.py              # agreement, over/under-triage, serious misses
python ai/train_severity_model.py --include-feedback   # retrain with staff labels (weight 3)
python ai/evaluate_severity.py            # all release gates must pass before deploying
```
Rules of thumb:
* Wait for at least ~50 staff decisions (including confirmations) before using `--include-feedback`.
* The export holds real ticket text. It is git-ignored and docker-ignored; keep it that way.
* Agent comments are NOT used as training text (they are written after the decision).
* Never edit a hold-out CSV to make a gate pass.
* See `LABELING_GUIDE.md` so staff apply the same meaning of Low / Medium / High / Critical.

`needsReview` now means only "the model is unsure" (confidence below 0.65, or text too short /
not English). Physical hazards have their own flag, `safetyHazard`, shown as a separate notice.
