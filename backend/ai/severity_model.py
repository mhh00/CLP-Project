from __future__ import annotations

from functools import lru_cache
from pathlib import Path
import re
import subprocess
import sys

import joblib

from .severity_rubric import (
    BENIGN_CONTEXT,
    CRITICAL_RULES,
    EVENT_NEGATION,
    HIGH_SECURITY_RULES,
    HIGH_SERVICE_RULES,
    LOW_PATTERNS,
    MEDIUM_PATTERNS,
    ATTEMPT_BLOCKED,
    NEGATION_GUARD,
    RUBRIC_VERSION,
    SAFETY_FLOOR,
    SAFETY_LOOKALIKES,
    SAFETY_RULES,
    SECURITY_VOCAB,
    SEVERITY_ORDER,
    SERVICE_OK,
)


BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / "models" / "severity_model.joblib"

MODEL_VERSION = "tfidf-logreg-v3+risk-rules-v5"

REVIEW_CONFIDENCE_THRESHOLD = 0.65


def clean_text(text: str) -> str:
    """Normalize ticket text before it reaches the model or rules."""
    text = str(text or "")
    text = text.replace("\u2019", "'").replace("\u2018", "'")

    text = re.sub(r"https?://\S+|www\.\S+", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"\b(ticket|case|request)[-_ ]?\d+\b", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"\s+", " ", text)

    return text.strip().lower()


def combine_ticket_text(title: str, description: str) -> str:
    """Build the exact text format used by training and prediction."""
    return clean_text(f"{title}\n{description}")


# --------------------------------------------------------------------------
# Rules
# --------------------------------------------------------------------------

def _match_rule(text: str) -> tuple[str | None, str | None]:
    """Return (severity, rule_name) for the first matching rule, else (None, None)."""
    normalized = clean_text(text)

    negated = bool(NEGATION_GUARD.search(normalized))
    blocked = bool(ATTEMPT_BLOCKED.search(normalized))
    benign = bool(BENIGN_CONTEXT.search(normalized))
    event_negated = bool(EVENT_NEGATION.search(normalized))
    service_ok = bool(SERVICE_OK.search(normalized))

    if not negated:
        for rule in () if blocked else CRITICAL_RULES:
            if rule.weak and benign:
                continue
            if rule.action and event_negated:
                continue
            if rule.matches(normalized):
                return "Critical", rule.name

        if not benign:
            for rule in HIGH_SECURITY_RULES:
                if rule.matches(normalized):
                    return "High", rule.name

    if not service_ok:
        for rule in HIGH_SERVICE_RULES:
            if rule.matches(normalized):
                return "High", rule.name

    for pattern in MEDIUM_PATTERNS:
        if re.search(pattern, normalized):
            return "Medium", "medium work blockage"

    for pattern in LOW_PATTERNS:
        if re.search(pattern, normalized):
            return "Low", "low limited impact"

    return None, None


def _safety_hazard(text: str) -> str | None:
    """Name of the physical-safety rule that matched (fire, smoke, shock, ...), or None."""
    remainder = SAFETY_LOOKALIKES.sub(" ", clean_text(text))
    for rule in SAFETY_RULES:
        if rule.matches(remainder):
            return rule.name
    return None


def is_low_information(title: str, description: str) -> bool:
    """Public helper: too short or not readable by the English model."""
    return _low_information(combine_ticket_text(title, description))


def review_needed(title: str, description: str, confidence: float | None) -> bool:
    """
    The single definition of needsReview, used by predict_severity AND by the API
    (which only stores the confidence): low confidence or low-information text.
    """
    return (
        confidence is None
        or confidence < REVIEW_CONFIDENCE_THRESHOLD
        or is_low_information(title, description)
    )


def has_safety_hazard(title: str, description: str) -> bool:
    """Public helper used by the API to expose the hazard flag without storing it."""
    return _safety_hazard(combine_ticket_text(title, description)) is not None


def _rule_based_classification(text: str) -> str | None:
    """Severity suggested by explicit rubric rules, or None."""
    return _match_rule(text)[0]


def _raise_severity(predicted: str, minimum: str) -> str:
    """Never allow an explicit severity rule to be overridden by the model."""
    if SEVERITY_ORDER[predicted] >= SEVERITY_ORDER[minimum]:
        return predicted
    return minimum


# --------------------------------------------------------------------------
# Model
# --------------------------------------------------------------------------

def _prepare_model_if_missing() -> None:
    """
    Train the bundled severity model automatically when a fresh checkout
    does not contain the generated .joblib artifact.
    """
    if (
        MODEL_PATH.exists()
        and MODEL_PATH.stat().st_size > 0
    ):
        return

    MODEL_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    current_app = None

    try:
        from flask import current_app as flask_current_app
        current_app = flask_current_app
        current_app.logger.info(
            "AI severity model is missing; training the bundled model."
        )
    except Exception:
        pass

    subprocess.run(
        [
            sys.executable,
            str(BASE_DIR / "train_severity_model.py"),
            "--fast"
        ],
        cwd=str(BASE_DIR.parent),
        check=True
    )


@lru_cache(maxsize=1)
def get_model():
    """Load the model once per process and train it automatically if needed."""
    _prepare_model_if_missing()

    if not MODEL_PATH.exists():
        raise FileNotFoundError(
            f"Severity model could not be created: {MODEL_PATH}"
        )

    return joblib.load(MODEL_PATH)


def reload_model() -> None:
    """Call after retraining to pick up a new model file."""
    get_model.cache_clear()


def predict_severity(title: str, description: str) -> dict:
    """
    Predict ticket severity.

    1. The ML model proposes a severity and a confidence.
    2. Critical/High rules act as floors (can only raise).
    3. Medium/Low rules can adjust only when the model said Low or Medium.
    4. Rubric consistency: Critical means *security compromise*. If neither a
       Critical rule nor any security vocabulary supports it (or the text says
       it was a false alarm), a model-only Critical is capped at High.
    5. needsReview tells the UI/agent when a human should confirm.
    """
    model = get_model()
    text = combine_ticket_text(title, description)

    if not text:
        return {
            "severity": "Low",
            "modelSeverity": "Low",
            "confidence": 0.0,
            "ruleApplied": False,
            "ruleFloor": None,
            "ruleSeverity": None,
            "ruleName": None,
            "needsReview": True,
            "lowInformation": True,
            "safetyHazard": False,
            "rubricVersion": RUBRIC_VERSION,
            "modelVersion": MODEL_VERSION,
        }

    probabilities = model.predict_proba([text])[0]
    classes = list(model.classes_)
    best = max(range(len(classes)), key=lambda i: probabilities[i])

    return finalize_prediction(
        text,
        classes[best],
        float(probabilities[best]),
        {c: float(p) for c, p in zip(classes, probabilities)},
    )


def _low_information(text: str) -> bool:
    """Too short, or mostly non-Latin text the English model cannot read."""
    letters = re.findall(r"[^\W\d_]", text)
    if not letters:
        return True
    latin = sum(1 for c in letters if c.isascii())
    words = re.findall(r"[a-z']{2,}", text)
    return latin / len(letters) < 0.6 or len(words) < 3


def finalize_prediction(
    text: str,
    prediction: str,
    confidence: float,
    probabilities: dict | None = None,
) -> dict:
    """Combine an ML prediction with the rubric rules (also used by evaluation code)."""
    rule_severity, rule_name = _match_rule(text)

    final = prediction

    if rule_severity in {"Critical", "High"}:
        final = _raise_severity(prediction, rule_severity)
    elif rule_severity in {"Medium", "Low"} and prediction in {"Low", "Medium"}:
        final = rule_severity

    if (
        final == "Critical"
        and rule_severity != "Critical"
        and (
            not SECURITY_VOCAB.search(text)
            or NEGATION_GUARD.search(text)
            or BENIGN_CONTEXT.search(text)
            or EVENT_NEGATION.search(text)
            or ATTEMPT_BLOCKED.search(text)
        )
    ):
        if probabilities:
            final = max(
                (c for c in probabilities if c != "Critical"),
                key=lambda c: probabilities[c],
            )
        else:
            final = "High"

        if rule_severity == "High":
            final = _raise_severity(final, "High")

    hazard = _safety_hazard(text)
    if hazard:
        final = _raise_severity(final, SAFETY_FLOOR)
        rule_name = rule_name or f"physical safety: {hazard}"

    low_info = _low_information(text)

    # needsReview means "the MODEL is unsure". Physical hazards have their own
    # flag/banner (safetyHazard); they are not model errors, so they do not set this.
    needs_review = confidence < REVIEW_CONFIDENCE_THRESHOLD or low_info

    return {
        "severity": final,
        "modelSeverity": prediction,
        "confidence": confidence,
        "ruleApplied": rule_severity is not None and final != prediction,
        "ruleFloor": rule_severity if rule_severity in {"Critical", "High"} else None,
        "ruleSeverity": rule_severity,
        "ruleName": rule_name,
        "needsReview": needs_review,
        "lowInformation": low_info,
        "safetyHazard": bool(hazard),
        "rubricVersion": RUBRIC_VERSION,
        "modelVersion": MODEL_VERSION,
    }
