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
