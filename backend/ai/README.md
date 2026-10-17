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
node ai/test_ai_panel.js                   # AI panel logic (fast, fake DOM)
python ai/ui_browser_test.py               # real page + real server in a simulated browser (needs Node + npm)
python -m unittest ai.test_import_labeled -v   # importer
python ai/progress_check.py                # where am I? (add --run-gates)
python ai/test_severity_rules.py
```
Retrain after installing/upgrading scikit-learn: a pickled model is tied to the library version.
The Docker image trains its own model at build time.

## Limitations
Numbers describe this data only. Hold-out sets are small and were written by the same author as the
training data. English only. See `TESTING_ASSESSMENT.md`.

## Feedback loop (staff decisions make the AI better)

The AI sets a ticket's initial priority. Staff then give feedback in the **AI Severity
Assessment** panel:

* **Correct**: the ticket still has the AI's priority and staff agree. Recorded as
  "AI Feedback Correct".
* **Incorrect**: staff pick the right priority. The ticket's priority is changed (recorded as
  "Priority Changed") and "AI Feedback Incorrect" is recorded. On a **closed** ticket the feedback
  is still saved for training but the priority is left unchanged, like every other closed-ticket rule.
* **Run AI assessment**: shown when a ticket has no assessment (for example the AI was down when it
  was created). Staff opening such a ticket also trigger an automatic assessment.
* "Correct" is only offered while the ticket still has the AI's priority; otherwise the server
  would refuse it. One feedback per ticket.

All of it is written to `ticket_history` and the audit log ("AI override: Yes/No", "AI agreed: Yes/No").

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

## Model availability
The model file is built per machine (it is git-ignored). `app.py` prepares it at start-up and
`ai/severity_model.ensure_model()` does the same if it is ever missing, **one process at a time**:
other workers wait for it instead of training too, training is written to a temp file and renamed
(nobody reads a half-written model), and after a failure the next attempts fail fast for 60 seconds
instead of retraining on every request.

## Getting more training data (and an honest test set)
See `AI_PHASE_GUIDE.md` (the whole plan) and `data_generation/GENERATOR_PROMPT.md`.

1. An AI writes tickets with no labels; **you** label them (`data_generation/labeling_sheet_template.csv`).
2. `python ai/import_labeled_tickets.py --input my_sheet.csv` validates, removes duplicates and near-copies,
   and splits ~70/30 into `data/human_train.csv` (trained on, weight 2) and `data/holdout_human.csv` (never trained on).
3. `python ai/evaluate_severity.py` reports the human hold-out and gates on it once it has 30+ tickets.

Why not let the AI label its own tickets: the test would only measure how well the model matches the generator's habits.

## Model file safety
`train_severity_model.py` writes `severity_model.joblib.sha256`; `get_model()` verifies it BEFORE the file is unpickled (a pickle can
run code). Ticket text is capped (300 / 8,000 characters) before any matching.

## Labels you corrected later
`python ai/import_labeled_tickets.py --input my_sheet.csv --update-labels` applies changed labels to tickets that were
imported before (they stay on the same side of the train/test split). Without the flag they are skipped.
`python ai/train_severity_model.py --no-human` trains without `human_train.csv` (the evaluator follows automatically).
