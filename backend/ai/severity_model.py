from __future__ import annotations

from pathlib import Path
import re

import joblib


BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / "models" / "severity_model.joblib"

SEVERITY_ORDER = {
    "Low": 0,
    "Medium": 1,
    "High": 2,
    "Critical": 3,
}


CRITICAL_PATTERNS = [
    r"ransomware",
    r"files? (are|were|have been) encrypted",
    r"all files .* locked",
    r"bitcoin (note|ransom)",
    r"data breach",
    r"data exfiltration",
    r"credentials? (were|was) stolen",
    r"account .* compromised",
    r"systems? .* compromised",
    r"confirmed malware",
    r"confirmed cyber.?attack",
    r"organization.?wide outage",
    r"company.?wide outage",
    r"entire (office|network|organization|company)",
    r"all users? .* (cannot|can't|unable|without)",
    r"production .* (down|offline|unavailable)",
]


HIGH_PATTERNS = [
    r"phishing",
    r"clicked .* phishing",
    r"entered .* (password|credentials)",
    r"malware",
    r"unauthorized access",
    r"suspicious login",
    r"security incident",
    r"network outage",
    r"server .* (down|offline|unavailable)",
    r"multiple users? .* (cannot|can't|unable)",
    r"multiple devices .* (cannot|can't|unable)",
]


def clean_text(text: str) -> str:
    """Normalize ticket text before it reaches the model."""
    text = str(text or "")

    text = re.sub(
        r"https?://\S+|www\.\S+",
        " ",
        text,
        flags=re.IGNORECASE,
    )

    text = re.sub(
        r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b",
        " ",
        text,
        flags=re.IGNORECASE,
    )

    text = re.sub(
        r"\b(ticket|case|request)[-_ ]?\d+\b",
        " ",
        text,
        flags=re.IGNORECASE,
    )

    text = re.sub(r"\s+", " ", text)

    return text.strip().lower()


def combine_ticket_text(
    title: str,
    description: str,
) -> str:
    """Build the exact text format used by training and prediction."""
    return clean_text(
        f"{title}\n{description}"
    )


def _rule_based_floor(text: str) -> str | None:
    normalized = clean_text(text)

    for pattern in CRITICAL_PATTERNS:
        if re.search(pattern, normalized):
            return "Critical"

    for pattern in HIGH_PATTERNS:
        if re.search(pattern, normalized):
            return "High"

    return None


def _raise_severity(
    predicted: str,
    minimum: str,
) -> str:
    if (
        SEVERITY_ORDER[predicted]
        >= SEVERITY_ORDER[minimum]
    ):
        return predicted

    return minimum


def predict_severity(
    title: str,
    description: str,
) -> dict:
    """Predict severity using the trained model and security safety rules."""
    if not MODEL_PATH.exists():
        raise FileNotFoundError(
            f"Severity model not found: {MODEL_PATH}"
        )

    model = joblib.load(MODEL_PATH)

    text = combine_ticket_text(
        title,
        description,
    )

    prediction = model.predict([text])[0]

    confidence = None

    if hasattr(model, "predict_proba"):
        probabilities = model.predict_proba([text])[0]
        confidence = float(max(probabilities))

    rule_floor = _rule_based_floor(text)

    final_prediction = prediction

    if rule_floor is not None:
        final_prediction = _raise_severity(
            prediction,
            rule_floor,
        )

    return {
        "severity": final_prediction,
        "modelSeverity": prediction,
        "confidence": confidence,
        "ruleApplied": (
            rule_floor is not None
            and final_prediction != prediction
        ),
        "modelVersion": "tfidf-logistic-regression-v1",
    }
