# Finishing the AI phase: step by step

Run `python ai/progress_check.py` (from `backend/`) at any time. It prints which steps are done and what to do next.
The step numbers below match its output. Add `--run-gates` to include the full evaluation.

## Where you are

| Built and tested | Still open |
|---|---|
| Model + rules, safety-hazard path, review flag | Labeling policy not settled with your supervisor (step 2) |
| Ticket creation sets the initial priority | No independent test data (steps 3-5) |
| AI panel: Correct / Incorrect / Run assessment | Not enough real staff decisions (step 7) |
| Feedback export, report and retraining | Rate limit on the AI routes (step 8c, with your security phase) |
| 34 unit, 34 end-to-end, 29 panel, 31 browser tests, 10+ gates | AI severity not in the support dashboard list (step 9) |
| Model integrity check + input caps (step 8a, 8b) | Final write-up with your own numbers (step 10) |

The code is ahead of the data. Steps 3 to 7 are what move your results; steps 8 to 10 close the loose ends.
Total effort: about 2 to 3 working days, most of it labeling.

---

## Step 1: Put the latest files in place and check them (30 minutes)

1. Unzip the latest package over your project (keep the folder structure).
2. From `backend/`: `python ai/train_severity_model.py`
3. Check: `python -m unittest ai.test_severity_pipeline ai.test_import_labeled` and `python ai/evaluate_severity.py`
4. Open a ticket as IT Support and click through the AI panel once yourself (I could only test it in a simulated browser).

**Done when:** the tests pass and the panel works in your browser.

## Step 2: Settle the labeling rules (1 hour, with your supervisor)

Your labels become the AI's definition of "correct", so they must follow one policy. Open `ai/LABELING_GUIDE.md` and answer
its 6 open questions. Under each, add a line that starts with `DECIDED:`.

**Done when:** `progress_check` shows step 2 DONE (it counts the 6 `DECIDED:` lines).

## Step 3: Generate tickets (1 to 2 hours)

1. Open `ai/data_generation/GENERATOR_PROMPT.md`. Paste the prompt into an AI chat.
2. Run it about 10 times, changing only the **Focus** line each time (the file lists 10). That gives about 500 tickets.
3. Paste every answer into ONE spreadsheet (keep the header row once).
4. Do not ask the AI to label. You label them in step 4.

Tips: use two different AI tools for half the runs each (less single-style bias). Expect to lose about 15% to duplicates later.
If Critical tickets end up scarce, run extra batches with the Focus line "real security incidents of every kind".

**Done when:** you have a spreadsheet with about 500 rows and columns `scenario,title,description`.

## Step 4: Label them yourself (about 3 hours for 500; split into sittings)

1. Add a `label` column (Low, Medium, High or Critical). Make it a dropdown list so typos are impossible.
2. Use `LABELING_GUIDE.md`. Unsure and not security-related: pick the lower level. Possible security compromise: pick the higher.
3. Do not look at any AI's opinion before you label.
4. Check your own consistency: a day later, re-label a random 50 tickets in a new `label2` column without looking at your first answers.
   (Better: a classmate or supervisor labels the same 50 in `label2`.)
5. Optional AI second opinion (second half of `GENERATOR_PROMPT.md`): use it only to find your mistakes.

**Done when:** every row has a label, and the 50-ticket agreement check shows kappa of 0.6 or more. Below 0.6, your guide is being
read two different ways; fix the guide first.

## Step 4b: Settle the label conflicts (about 1 hour)

After your first import, open `data/labeled_sheets/B3_review_candidates.csv`. It lists tickets whose labels conflict with each other or with the
written rubric, and tickets where the AI disagreed with high confidence. For each, decide who is right, fix the label in your sheet, and import again
with `--update-labels`. This step usually matters more than adding more tickets.

## Step 5: Import (30 minutes)

From `backend/`:

```
python ai/import_labeled_tickets.py --input my_sheet.csv --dry-run     # check only
python ai/import_labeled_tickets.py --input my_sheet.csv               # for real
```

The importer rejects bad labels, removes duplicates and near-copies (they would make your test set look better than it is),
splits about 70% training / 30% test in a way that never moves a ticket between them on later imports, and writes
`data/human_train.csv` and `data/holdout_human.csv`.

You can import in several batches (`--input a.csv --input b.csv` or run it again later).

**Targets:** 150+ training tickets with 15+ per severity, and 100+ test tickets with 10+ per severity. More training tickets help, but slowly: with 98 of your tickets the improvement curve was nearly flat, so label consistency matters more than volume.
Any class short? Generate another batch aimed at it and import again.

**Done when:** `progress_check` shows steps 3-4 and 5 DONE.

## Step 6: Retrain, evaluate, and learn from the errors (1 to 3 hours)

```
python ai/train_severity_model.py
python ai/evaluate_severity.py
```

Read the section **HUMAN-LABELED hold-out**. Its accuracy is your honest number. Expect it to be lower than the 88 to 89% on
my own test sets, because I wrote those. Whatever it is, that is what you report.

If scores DROP after an import (grouped CV or the blind sets), your labels disagree with the rest of the data. Check kappa and
`data/labeling_disagreements.csv`.

If a gate fails (human accuracy under 70%, Critical recall under 80%), run the **error loop**, at most 3 times:
1. Read the "Errors" list for the human hold-out.
2. For each error ask: **is my label wrong?** (fix it in the sheet, remove the old rows from the CSV files, import again) or
   **is the AI wrong?**
3. If the AI is wrong on a clear security phrasing, add a rule in `severity_rubric.py` plus a test in `test_severity_pipeline.py`.
4. If it is a pattern (for example "simple single-user fault is Low"), generate and label another batch of that pattern.
5. Retrain and evaluate again.

Rules you must not break: never edit `holdout_*.csv` to make a gate pass; never train on the test files; write down what you changed.

**Done when:** `python ai/progress_check.py --run-gates` shows step 7 DONE (every gate passes, including the human ones).
If you stop after 3 loops with a gate still failing, keep the honest number and describe the remaining errors in your report.

## Step 7: Real use of the system (about 2 hours, or 1 to 2 weeks passively)

1. Create at least 50 varied tickets in the website (use test employee accounts; copy tickets from your generated set).
2. As IT Support, press **Correct** or **Incorrect** on each. You need both kinds (about 15 or more corrections).
3. `python export_training_data.py`, then `python ai/feedback_report.py`, then
   `python ai/train_severity_model.py --include-feedback`, then `python ai/evaluate_severity.py`.

Be honest in the report: tickets you create yourself are real usage of the system, but they are not independent evidence.

**Done when:** `progress_check` shows step 6 DONE (50 decisions, with both agreements and corrections).

## Step 8: Secure the AI

| Item | Status |
|---|---|
| 8a Model file integrity: SHA-256 is written at training and checked before the file is unpickled | **Built.** A flipped byte in the model is refused |
| 8b Input caps: title 300 characters, description 8,000, cut before any pattern matching | **Built** |
| 8c Rate limit on `/ai-assess` and `/ai-feedback` | **Do with your security phase.** When you add the app-wide limiter (Flask-Limiter), decorate those two routes, for example `@limiter.limit("20 per minute")` |

For your security chapter, also list these as AI-specific threats you considered: keyword stuffing to inflate severity
(mitigated: advisory only, needsReview, human feedback), model file tampering (8a), oversized input (8b), training-data poisoning
(labels come from staff only; feedback is reviewed before retraining), and ticket text containing personal data
(the exported training file is git-ignored and docker-ignored).

**Done when:** `progress_check` shows 8a, 8b and 8c DONE.

## Step 9: Show the AI severity in the support dashboard list (1 to 2 hours)

Agents triage from the list, so the suggestion should be visible there. Ask me to build it (a column or badge in the support dashboard),
or do it yourself in `script-dashboard.js` / `support-dashboard.html` (the ticket list response already carries what you need for staff).

**Done when:** `progress_check` shows step 9 DONE.

## Step 10: Write up (2 hours)

Include:
1. What the AI does and how (model, rules, review flag, safety path, feedback loop). One diagram helps.
2. Your data: sources, how many tickets, who labeled, how kappa was measured, how duplicates were controlled.
3. Results with the honest numbers: grouped CV, **the human hold-out**, per-class precision and recall, the confusion matrix, Critical recall.
4. The story of the first 95% (leakage) and what you did about it. This is a strength, not an embarrassment.
5. Limitations: generated tickets, one labeler, small test set, English only, mistakes the review flag cannot see.
6. Security of the AI (step 8) and the feedback loop (privacy, who can change labels).
7. Appendix: the release gates and how to reproduce every number (`AI_PHASE_GUIDE.md` and `TESTING_ASSESSMENT.md`).

I can refresh the earlier report document with your final numbers. Send me the output of `python ai/evaluate_severity.py` and
`python ai/progress_check.py --run-gates`.

---

## Definition of done

- [ ] `python ai/progress_check.py --run-gates` shows no TODO
- [ ] Human-labeled test set of 100+ tickets, 10+ per severity, never trained on
- [ ] Human hold-out gates pass (or the remaining failures are documented honestly)
- [ ] 50+ staff decisions, both Correct and Incorrect
- [ ] All tests pass: unit, importer, end-to-end, panel, browser
- [ ] The report uses your numbers, not mine

## If you run out of time (minimum credible path)

1. Step 2 (1 hour), 3 and 4 with 250 tickets instead of 500 (3 hours), step 5 and 6 (1 hour).
2. Step 7 with 30 tickets, step 10.
3. State plainly in the report that the test set is small. A small honest set beats a large flattering one.

## Stuck? Quick answers

| Problem | What to do |
|---|---|
| Importer says "INVALID labels" | Open the listed row numbers; the label must be exactly Low, Medium, High or Critical |
| Importer drops many "near-copies" | The AI wrote paraphrases. Run more batches with different Focus lines |
| Not enough Critical tickets | Generate batches with Focus "real security incidents of every kind" |
| Scores fell after importing | Labels inconsistent with the rubric. Check kappa and `labeling_disagreements.csv` |
| Human accuracy is low | Do the error loop in step 6. Then report the number honestly |
| Windows shows odd characters in the CSV | Save as "CSV UTF-8" |
| `progress_check` says the export is old | Run `python export_training_data.py` again |
