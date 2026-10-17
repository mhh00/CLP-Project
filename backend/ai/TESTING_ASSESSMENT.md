# Testing Assessment - Severity AI

## 1. Scope
The severity classifier and rule engine in `backend/ai/`, and its integration in ticket creation.

## 2. Method
| Level | What | Where |
|---|---|---|
| Unit | Rule patterns, guards, floors, low-information detection | `test_severity_rules.py`, `test_severity_pipeline.py` |
| Integration | Prediction stored on ticket creation; an AI failure never blocks ticket creation; user priority not overwritten | `test_severity_pipeline.py::FlaskIntegration` |
| Model validation | Scenario-grouped 5-fold CV (no scenario in both train and test) | `evaluate_severity.py` |
| Independent hold-out | 65 unseen tickets, frozen before any fixes, run once | `data/holdout_blind.csv` |
| Safety invariants | Real incidents never fall below Critical/High; benign security wording is not Critical; outages are not Critical | `test_severity_pipeline.py` |
| Robustness | empty, garbage, 5000-char, emoji, non-English input | `test_severity_pipeline.py` |
| Performance | < 250 ms per prediction after warm-up (model cached) | `test_severity_pipeline.py` |

## 3. Findings on the original implementation
| # | Finding | Evidence |
|---|---|---|
| 1 | Reported 95% accuracy was inflated by leakage | Data = 101 scenarios x 4 paraphrases; random split put paraphrases in train and test. Grouped CV: 73% |
| 2 | Poor performance on realistic tickets | 46-ticket set: 48% accuracy, **20% Critical recall** |
| 3 | Training labels contradicted the rubric | 13 of 25 "Critical" scenarios were outages; the rubric says outages are not Critical |
| 4 | Rules over- and under-fired | Any "ransomware" mention was Critical; real incidents with different wording were missed; no negation handling |
| 5 | Confidence was unusable | Mean 0.39 correct vs 0.39 wrong |
| 6 | Model not connected to the app | `ai_predictions` had 0 rows |
| 7 | AI absent from Docker | CSVs and model were in `.dockerignore` |
| 8 | README described a dataset that was not used | Kaggle dataset vs `issues.csv` |

## 4. Results after remediation
| Measure | Before | After |
|---|---|---|
| Scenario-grouped CV accuracy | 73% | **84.7%** |
| Grouped CV Critical recall | n/a | **91.3%** |
| Blind hold-out accuracy | 51% | **86.2%** first run (87.7% after later fixes - treat as indicative) |
| Blind Critical recall | 12% | **93.8%** (15/16) |
| False Criticals on blind set | n/a | **0** |
| Confidence correct vs wrong | 0.39 / 0.39 | 0.72 / 0.52 |
| Errors flagged `needsReview` (blind) | n/a | 62% (vs 25% of correct predictions) |
| Automated tests | 14 rule tests | 14 + 12 pipeline/integration tests, all passing |

## 5. Known limitations / residual risk
- Hold-out sets are small (65 / 46) and written by the same author as the training data. Results are optimistic until tested on tickets written by other people.
- The original dataset is synthetic. Production tickets will differ.
- Misses on the blind set: some Low-vs-Medium confusion, and a Critical report with heavy typos ("somone hakced my account").
- Rules are regular expressions: they handle common negations, not arbitrary language. English only.
- `needsReview` for rule/model disagreement is not stored in the database (only confidence is), so the UI flag is confidence-based.
- No feedback loop yet: agent overrides of the AI suggestion are not captured as new labelled data.

## 6. Recommended next steps
1. Have 2-3 other people write 30+ tickets each; label with the rubric; add to `holdout_blind.csv`. Measure inter-annotator agreement.
2. Log when an agent changes the AI suggestion; retrain periodically on those corrections.
3. Show `needsReview` and the suggested severity in the agent UI.
4. Re-run `evaluate_severity.py` in CI; fail the build on a gate failure.


---

# Round 2 - gaps found by manual testing

## Trigger
Manual use of `try_severity.py` showed "the computer cought on fire" rated **Low**, and "I clicked a link and typed my password" rated **Medium**.

## Method
A second probe set (`holdout_blind_v2.csv`, 51 tickets) was written and frozen **before** any fix, covering areas round 1 never tested. Baseline recorded, fixes made, set run once, then regression-gated.

## Baseline (before fixes)
| Probe group | Accuracy |
|---|---|
| Physical safety hazards | **10%** |
| Credential theft phrased casually | **33%** |
| Keyword stuffing | fooled into Critical |
| Overall | 56.9% (Critical recall 60%) |

Root cause: the rubric and training data had no concept of physical safety, and the "consistency cap" added in round 1 downgraded real credential-theft reports that lacked trigger words.

## Changes
- New physical-safety path: High floor, `safetyHazard` flag, forced review, look-alike filter, configurable `SAFETY_FLOOR`.
- Credential/social-engineering rules generalised (typed or gave a password after a link, call, text, survey; MFA code shared; remote tool installed for a caller; suspected virus), each with exclusions for normal password resets.
- Multi-user outage wording ("every single operator", "all tills").
- 48 more hand-written tickets (hazards, credential theft, benign near-misses, low-urgency requests, multi-user outages).
- Regression tests for every case above; evaluator now gates the v2 set.

## Results
| Measure | Round 1 | Round 2 |
|---|---|---|
| Grouped CV accuracy | 84.7% | **86.4%** |
| Grouped CV Critical recall | 91.3% | 89.3% |
| v1 blind accuracy / Critical recall | 87.7% / 94% | **89.2% / 94%**, 0 false Criticals |
| v2 accuracy (baseline 56.9%) | | **88.2%**, within one level 98% |
| v2 safety hazards caught | 10% | **100%** (10/10) |
| v2 look-alikes wrongly flagged | n/a | **0/8** |
| Automated tests | 26 | 30, all passing |

## Honest notes
- The evaluator caught two regressions introduced during round 2 (a gift-card rule that fired on an attempted scam, and a vocabulary change that re-allowed false Criticals); both were fixed and are covered by tests.
- v2 was seen after its first run, and one rule ("suspected infection") was added because of it, so the final v2 score is indicative, not clean. Its pre-fix baseline (56.9%) is the clean number.
- Grouped-CV Critical recall dipped (91.3% to 89.3%). Probably noise at this data size, but it is worth watching.
- Known limitation: deliberate keyword stuffing ("ransomware breach hacked ... just kidding, new desk lamp") still scores Critical. It is flagged `needsReview`, and the AI only suggests, so the risk is wasted triage time, not a wrong automatic action.
- Several look-alike labels are subjective (Low vs Medium); they are scored by exact match, so the true error is smaller than the raw percentage suggests (98% are within one level).

---

# Round 4 - fixes driven by real staff decisions

## Trigger
The project owner exported 12 hand-written tickets with the AI result and the administrator's final
priority (`ai/data/generated/ticket_training_export.jsonl`). It was the first evidence not written by the AI's author.

## Findings
| # | Finding | Evidence | Fix |
|---|---|---|---|
| 1 | Two security incidents rated **Low at 87% confidence** | "someone get access to the admin user" (typo "unauthorize"); admin set Critical | New rules for someone gaining access to a privileged account, typo-tolerant "unauthorized access" |
| 2 | Physical theft rated Low (81%) | "Someone stole my PC RAMs"; admin set High | New High rule for theft of equipment |
| 3 | **Every ticket had two identical predictions** | `record_ai_severity` was called twice in ticket creation (a leftover hook from an earlier delivery, made redundant by the owner's own integration) | Duplicate call removed; export also collapses old duplicates; e2e test asserts exactly one |
| 4 | **Survivorship bias in the feedback data** | 12 of 12 records are overrides; agreement was unmeasurable | "Confirm priority is correct" button and `Priority Confirmed` history entry; export, report and training read confirmations |
| 5 | 9 of 12 were over-triaged simple issues | Admin convention: simple single-user fault = Low | Not a rule bug: a labeling-policy question. `LABELING_GUIDE.md`; more staff labels needed |
| 6 | `needsReview` mixed model doubt with safety hazards, and the API used a different definition than the AI module | Review flag did not discriminate on the adversarial set | One definition (`review_needed`): confidence < 0.65 or unreadable text. Hazards have their own flag |
| 7 | Exported ticket text would be copied into the Docker image | `.dockerignore` did not exclude `ai/data/generated/` | Added |

## Results
| Measure | Before | After |
|---|---|---|
| Agreement with the 12 staff decisions | 0/12 | 3/12 (the 3 security tickets). The remaining 9 are the labeling-policy question. Out-of-fold when also trained on: 5/12 |
| Cross-validation accuracy / Critical recall | 86.4% / 89.3% | 86.4% / 89.3% (no regression) |
| Blind set 1 accuracy / Critical recall | 89.2% / 94% | 89.2% / 94% |
| Blind set 2 accuracy | 88.2% | 88.2% |
| Review flag, cross-validation | catches ~31% of errors (threshold 0.50) | catches 71% of errors, flags 30% of tickets |
| End-to-end checks | none in project | 20 checks (fail on the original code in 6 places: negative control) |
| Panel logic checks | none | 17 |

## Honest notes
* The 3 security fixes were made by looking at those tickets, so 3/12 is a regression check, not independent evidence.
* The 12 records are all overrides, so 0/12 and 3/12 understate true agreement. The confirm button fixes this going forward.
* Mistakes made at HIGH confidence (87%) are invisible to the review flag. Only more staff labels and rules can catch them.
* The model was NOT retrained on the 12 tickets by default. With `--include-feedback` the out-of-fold agreement is 5/12, so 12 labels are not enough to teach the Low-versus-Medium convention.

---

# Round 5 - AI assessment panel and model availability

## Trigger
The project owner reported the AI assessment as "kind of broken" after the panel was redesigned
around Correct / Incorrect feedback.

## Method
The panel was driven in a simulated browser (the real page and scripts against the real server),
which exposed problems that backend tests and a fake-DOM test could not.

## Findings (all reproduced before fixing)
| # | Problem | Fix |
|---|---|---|
| 1 | Error messages stacked up and never cleared (the JS wrote to `aiAssessmentMessage`, which was missing from the HTML). After a successful save, three old errors were still shown next to "feedback recorded" | Message element added; one status line, replaced and cleared on every render |
| 2 | "Correct" was offered when the ticket's priority differed from the AI, then refused by the server | Hidden in that case; help text explains; "Incorrect" pre-selects the staff priority |
| 3 | Tickets assessed after creation said "differs from the original AI severity" although the AI never set their priority | Explicit marker ("AI Assessment Added Later") and different wording |
| 4 | `/ai-assess` existed but nothing in the UI called it; with the AI down a ticket had no way to get an assessment or any priority change | "Run AI assessment" button, with the server's error shown and retry |
| 5 | Feedback on a **closed** ticket changed its priority (`Low -> Critical`), bypassing the closed-ticket rule | Feedback is saved for training but the closed ticket is not modified |
| 6 | With the model file missing, the first web request trained the model inside the request; three simultaneous requests started three trainings writing the same file (15.9 s each) | Single-flight lock, atomic write, 60 s failure cool-down (6.7 s total for three requests; 0.00 s on a repeat failure) |
| 7 | A first heuristic for "the AI did not choose the priority" (a 2-minute gap) was wrong when a ticket was opened seconds after creation | Replaced by an explicit history marker (caught by the browser test) |

## Results
| Check | Before (version received) | After |
|---|---|---|
| Browser test (real page, real server) | 12 failures + crash | 31 / 31 |
| End-to-end backend test | n/a | 34 / 34 (fails in 4 places on the received code) |
| Fast panel test | n/a | 29 / 29 |
| Unit tests | 22 | 28 (model preparation covered) |
| Evaluation gates | pass | pass (no change to the model) |

## Open decision (not changed)
Staff can no longer change a priority anywhere except the AI panel's "Incorrect" action, and only
one feedback is accepted per ticket. After the first review a priority cannot be adjusted again from
the UI, even if the situation changes. If tickets must be re-prioritised, add an "Adjust priority"
control and decide whether the training label is the first or the last decision.

---

# Round 6 - data kit, human hold-out, progress tracking, AI hardening

* **Human-labeled data path:** generator prompt (no labels from the generator), labeling sheet, `import_labeled_tickets.py`
  (label validation, exact and near-duplicate removal, optional second labeler with Cohen's kappa, stable train/test split that
  never moves a ticket between sets, scenario grouping), `human_train.csv` (weight 2), `holdout_human.csv` (gated from 30 tickets:
  accuracy >= 0.70, within one level >= 0.90, Critical recall >= 0.80 when 5+ Critical).
* **Rehearsal with junk:** 160 random-label tickets imported, trained and evaluated: human hold-out accuracy 32% and grouped CV dropped
  below its gate, so the gates cannot be fooled by bad labels.
* **Bugs found in the new importer by its own tests:** exact copies of existing tickets slipped through; re-importing an already imported
  sheet crashed (empty-table typing). Both fixed and covered.
* **`progress_check.py`:** one line per step, with the next action.
* **AI hardening:** SHA-256 integrity check before the model is unpickled (a flipped byte is refused) and input length caps (a 4 MB ticket predicts in under 3 s).
  Rate limiting is left for the app-wide limiter in the security phase.
* **Tests:** 34 pipeline + 10 importer unit tests.

---

# Round 7 - first real human-labeled data (200 tickets, B3 set)

## What was done
200 AI-written tickets were labeled by the project owner (Low 85, Medium 72, High 32, Critical 11), imported with a 50/50 split:
98 for training, **102 held out** (Low 43, Medium 40, High 13, Critical 6). No duplicates or near-copies were found.

## Results on the 102 held-out tickets (never trained on)
| Version | Accuracy | Within one level | Critical recall | False Critical |
|---|---|---|---|---|
| (a) original code | 53.9% | 91.2% | 5/6 | 6 |
| (b) + rule fixes | 55.9% | 93.1% | 6/6 | 4 |
| (c) + trained on the other 98 | 56.9% | 95.1% | 6/6 | 2 |

Main weakness: Low versus Medium (28 of 44 errors). The release gate `human_accuracy` (>= 0.70) FAILS at 0.57 and was not lowered.
Learning curve (0 / 25 / 50 / 75 / 100% of the 98): 54.9 / 53.9 / 56.1 / 57.3 / 56.9%. More data helps slowly.

## Findings
| # | Finding | Action |
|---|---|---|
| 1 | Real tickets are far harder than the author's own test sets (88% there, 57% here) | Report the human number |
| 2 | Rule bugs: "shared drive" read as the act of sharing; "report/reporting" matched "repo"; "disconnects by itself" read as remote hijack | Fixed, with tests |
| 3 | Real security misses: invitations sent from the user's account, command window after opening a file from an unknown USB | Rules added, with tests |
| 4 | After adding the human data, "the internet is gone for the whole office" fell from High to Low (rule gap: "gone/dead/out") | Rule added, with tests |
| 5 | The owner's labels conflict with each other in places (same scenario Critical vs High; personal-cloud sync High vs Medium) and sometimes with the written rubric (exposure and unauthorized access labeled High) | `B3_review_candidates.csv` and three new questions in LABELING_GUIDE.md |
| 6 | Two labeling conventions are now mixed in training (the owner's and the author's curated set), so the author's own sets changed: 7 tickets better, 6 worse, 1 unchanged-wrong | Settle the policy, then review the author's curated tickets |

## Honest notes
* The rule fixes in 2-4 were made after the author saw these tickets. (a) is clean; (b) and (c) are indicative, because those rules were
  written knowing which tickets failed. A fresh batch (B4) is the clean test.
* Six of the owner's High/Critical tickets were rated lower by the AI, mostly at 27 to 45% confidence (suspicious QR code, Defender alert,
  unattended workstation, public printout). Mistakes the review flag can see; the flag now marks about 60% of tickets, which is noisy.
* One labeler, 200 tickets: label consistency is unmeasured. A second labeler on a random 50 (kappa) is the cheapest next test.

---

## Round 7 addendum: why the accuracy is capped, and the trade-off of training on these labels
**The labels, not the amount of data, set the ceiling.**
* Learning ONLY from the 200 labeled tickets, Low-versus-Medium is predicted at 61% (always guessing Low gives 54%).
* The words that separate the labels' Medium from Low are topics (locked, scanner, VPN), not impact. Cues such as deadline, cannot,
  workaround appear about equally in Low and Medium tickets (for example "cannot do the task": Low 8%, Medium 17%). The labels follow
  "what kind of problem it is"; the written rubric says "how much it delays work"; and AI-written tickets rarely state impact.
* Conflicting pairs, with the full text, are in `labeled_sheets/B3_review_candidates.csv`.

**Trade-off of training on these labels** (rule fixes in both columns):
| Test set | Without B3 labels | With B3 labels |
|---|---|---|
| Grouped cross-validation | 86.4% | 80.3% |
| Blind set 1 (65) | 89.2% | 92.3% |
| Blind set 2 (51) | 88.2% | 82.4% |
| Dev set (49) | 85.7% | 89.8% |
| B3 held-out (102) | 55.9% | 56.9% |

Net: neutral. `python ai/train_severity_model.py --no-human` trains without them while the policy is being settled.
The review flag marks 61% of the B3 held-out tickets when trained with them (45% without), too many to be a useful filter.

Per class on the B3 held-out tickets (final): Low recall 63%, Medium 50%, **High 38% (5 of 13)**, Critical 100% (6 of 6);
accuracy 56.9% with a 95% margin of error of about +/- 10 points.
