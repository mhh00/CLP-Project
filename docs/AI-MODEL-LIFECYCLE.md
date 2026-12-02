# AI severity model lifecycle

This guide explains how the helpdesk's AI severity assessment is trained, used, checked and improved. It reflects the current implementation in backend/ai. The AI is a decision-support feature: IT Support staff remain responsible for reviewing the ticket and setting the correct priority.

## 1. What the model does

The model reads a ticket's **title and description** and suggests one of four severities: Low, Medium, High or Critical.

The current model version in backend/ai/severity_model.py is:

~~~text
tfidf-logreg-v3+risk-rules-v5
~~~

The machine-learning pipeline uses:

- TF-IDF word n-grams (one- and two-word features).
- TF-IDF character n-grams (three- to five-character features).
- Logistic Regression to estimate the severity class and confidence.

After the model predicts a class, severity rules apply the project's rubric. Critical and High rules act as floors and can raise the result; they cannot be lowered by the model. Medium and Low rules can adjust only a model result that is already Low or Medium. A model-only Critical prediction is constrained unless the text supports a security compromise.

Physical-safety hazards are detected separately. The current safety floor is High, and a safety warning is returned separately from the model uncertainty flag.

The system sets needsReview when confidence is below 0.65 or the title/description is low-information. The model is English-focused. Very short, unclear or Arabic-language tickets should be reviewed manually. Title input is capped at 300 characters and description input at 8,000 characters before prediction/rule processing.

## 2. Training data

The training loader is backend/ai/dataset.py. It combines the following sources:

| Source | File(s) | Use |
|---|---|---|
| Original synthetic scenarios | ai/data/issues.csv and ai/data/sample_utterances.csv | Reporter wording is paired with original severity labels; label corrections in label_overrides.csv bring the labels in line with the project's rubric. |
| Curated tickets | ai/data/curated_tickets.csv | Hand-written examples using ticket-style title and description text. |
| Human-labelled examples | ai/data/human_train.csv | Optional imported examples labelled by a person; each receives a training weight of 2. |
| Staff feedback | ai/data/generated/ticket_training_export.jsonl | Optional real ticket title/description with a final staff priority; included only when training is explicitly run with --include-feedback and weighted 3. |

The project also has separate hold-out files, including holdout_blind.csv, holdout_blind_v2.csv, holdout_dev.csv and, when available, holdout_human.csv. Hold-out tickets must not be added to training or edited just to make an evaluation gate pass.

The original synthetic data contains paraphrases of the same scenarios. The evaluator therefore uses scenario-grouped cross-validation so paraphrases from one scenario are not split between training and validation folds.

## 3. How staff feedback is collected

When an IT Support agent reviews the AI panel, they can confirm that the recommendation is correct or mark it incorrect and choose the correct severity. Other manual priority changes are also recorded in ticket history.

The feedback export uses the final priority recorded or confirmed by an IT Support agent or Administrator as the label. The export includes the ticket's title and description, AI prediction information, priority decision history and agent comments for analysis. It intentionally excludes usernames, email addresses, IP addresses, passwords and attachments.

Agent comments are retained in the feedback record for review, but they are **not** used as model input. They are written after the original priority decision and would leak information about the label into a model that is intended to assess the ticket at submission time.

Collect both agreements and corrections. If only corrections are exported, the dataset over-represents disagreements and cannot measure how often staff agree with the AI. The project AI guide recommends waiting for about 50 staff decisions, including confirmations, before using staff feedback for retraining.

**Feedback does not automatically retrain the deployed model.** Staff decisions are stored in the application. A maintainer must export them, review the report, explicitly retrain with feedback and evaluate the resulting model.

## 4. Normal training and evaluation workflow

Run the commands from the backend directory.

### Step 1: Check the available data and progress

~~~bash
python ai/progress_check.py
~~~

To include the full evaluation gates in the progress check:

~~~bash
python ai/progress_check.py --run-gates
~~~

### Step 2: Train the model

For a full hyper-parameter search:

~~~bash
python ai/train_severity_model.py
~~~

This compares word-only and word-plus-character TF-IDF configurations with several Logistic Regression regularisation values using scenario-grouped cross-validation. It writes the trained model, its SHA-256 file and training_report.json under ai/models.

To omit the human-labelled training file while the labeling policy is still being settled:

~~~bash
python ai/train_severity_model.py --no-human
~~~

The Dockerfile uses the fast build option:

~~~bash
python ai/train_severity_model.py --fast
~~~

The fast option skips the hyper-parameter search and uses the fixed word-plus-character configuration selected in the script. It still trains the model in the image build environment and writes a training report.

### Step 3: Evaluate the model

~~~bash
python ai/evaluate_severity.py
~~~

The evaluator reports scenario-grouped cross-validation, blind hold-out results, the v2 safety/credential/look-alike hold-out, the development hold-out and the human-labelled hold-out when available. It checks for hold-out leakage and returns a non-zero exit code when a release gate fails.

The current release gates include:

| Measure | Required result |
|---|---:|
| Scenario-grouped CV accuracy | At least 0.80 |
| Blind hold-out accuracy | At least 0.80 |
| Blind Critical recall | At least 0.90 |
| Blind false Critical predictions | 0 |
| Blind v2 accuracy | At least 0.80 |
| Blind v2 predictions within one severity level | At least 0.95 |
| Physical-safety recall on v2 | 1.00 |
| Look-alike false safety hazards on v2 | 0 |
| Grouped-CV error catch rate for needsReview | At least 0.60 |

The human-labelled hold-out becomes a release gate when it contains at least 30 tickets. Its gates are accuracy of at least 0.70 and within-one-level accuracy of at least 0.90. Critical recall must be at least 0.80 when the human hold-out has at least five Critical examples.

Review class-level precision and recall, the confusion matrix, Critical recall, false Critical predictions, the hold-out leakage check and individual misclassified examples. Do not rely only on overall accuracy. Keep the actual evaluation output with the project report and record the model/data version used.

### Step 4: Inspect the model interactively

To enter test scenarios manually:

~~~bash
python ai/try_severity.py
~~~

To assess a CSV file:

~~~bash
python ai/try_severity.py --csv path/to/tickets.csv
~~~

Use the output to investigate mistakes, not to replace the formal hold-out evaluation.

## 5. Use staff feedback for a later training run

From the backend directory, run:

~~~bash
python export_training_data.py
python ai/feedback_report.py
python ai/train_severity_model.py --include-feedback
python ai/evaluate_severity.py
~~~

What each command does:

1. export_training_data.py reads the helpdesk database and writes eligible staff-labelled ticket records to ai/data/generated/ticket_training_export.jsonl.
2. feedback_report.py reports agreement between AI and staff, over-triage, under-triage, serious misses and how often the review flag catches mistakes.
3. train_severity_model.py --include-feedback explicitly adds the exported staff decisions to the training data with weight 3.
4. evaluate_severity.py checks the resulting model against the project's cross-validation and hold-out release gates.

The export contains real ticket text. It is excluded from Git and from the Docker build context because it may contain confidential operational information. Keep it protected and include it in approved backups. Never publish it or add it to a commit.

### Important current deployment limitation

The current Dockerfile runs the training command with --fast during every image build. The Docker build context excludes ai/data/generated and excludes local joblib model artifacts. Therefore, running the feedback-training command on a developer machine does **not** by itself cause a later Docker image build to include that staff-feedback-trained model. The image build trains from the data available inside the build context, without the generated staff feedback export.

A reviewed, feedback-trained model is therefore not automatically promoted to the deployed image by running docker compose up --build -d. Promoting feedback-trained model artifacts into a deployment needs a deliberate, secure build/release process that preserves data privacy, model integrity, dependency compatibility and the evaluation gates. Do not try to bypass the Docker ignore rules by copying real ticket exports into the image.

## 6. Model files, startup and integrity

The model files are generated under backend/ai/models:

- severity_model.joblib — trained scikit-learn pipeline.
- severity_model.joblib.sha256 — SHA-256 digest used to check the model before it is loaded.
- training_report.json — training data counts, selected configuration, grouped-CV results and training notes.

The joblib file is ignored by Git and generated for the current Python/scikit-learn environment. The Docker image trains its own model. Retrain after changing scikit-learn or other model dependencies rather than copying a model file from an incompatible environment.

The model loader verifies the SHA-256 digest before calling joblib.load, because joblib uses pickle-based loading. This detects accidental corruption or a model file that does not match its saved digest; it is not a replacement for file permissions, because an attacker able to replace both files could replace the digest too.

At application startup, ensure_model checks whether the model exists. If it is missing, one process trains it while other workers wait. Training writes a temporary model and atomically renames it when complete. After a failure, a short cooldown prevents repeated training attempts on every request.

## 7. Interpreting current results honestly

The tracked training_report.json is a record of a particular training run, not a permanent performance guarantee. Its current snapshot reports 611 training rows across 312 scenarios. The grouped cross-validation ML-plus-rules result in that report is approximately:

- Accuracy: 86.4%.
- Macro F1: 86.2%.
- Critical recall: 89.3%.

These are results on the project's own dataset. They are not a guarantee of accuracy on future organisational tickets. Several hold-out sets were authored within the project, and the model is English-focused. The most meaningful further evidence is a larger set of tickets written by different people and labelled independently under the same rubric.

Always run the evaluator again after changing labels, rules, model dependencies or the training data. Report the current output rather than repeating historical figures as if they were new results.

## 8. Data and labeling rules

- Read ai/LABELING_GUIDE.md before labelling or resolving disagreements.
- Use ai/import_labeled_tickets.py to validate and import human-labelled ticket sheets.
- Keep training and hold-out sets separate. Do not edit hold-out files to make the gates pass.
- Keep an independent record of what data, rules and code changed between training runs.
- Do not use passwords, authentication codes, unrelated personal data or confidential attachment content as training material.
- Treat the AI as advisory. Human staff must decide the final severity, particularly for safety, security, unclear or low-confidence tickets.

## 9. Related implementation guides

- [AI README](../backend/ai/README.md) — model commands, data and feedback workflow.
- [AI phase guide](../backend/ai/AI_PHASE_GUIDE.md) — project-specific AI development plan.
- [Labeling guide](../backend/ai/LABELING_GUIDE.md) — consistent severity labeling.
- [AI testing assessment](../backend/ai/TESTING_ASSESSMENT.md) — validation history, results and limitations.
- [Architecture overview](ARCHITECTURE.md) — how the AI component fits into the application.
