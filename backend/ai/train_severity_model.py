from __future__ import annotations

from pathlib import Path
import json
import re

import joblib
import pandas as pd

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline


BASE_DIR = Path(__file__).resolve().parent
ISSUES_PATH = BASE_DIR / "data" / "issues.csv"
UTTERANCES_PATH = BASE_DIR / "data" / "sample_utterances.csv"
MODEL_DIR = BASE_DIR / "models"
MODEL_PATH = MODEL_DIR / "severity_model.joblib"
REPORT_PATH = MODEL_DIR / "training_report.json"

TARGET_LABELS = {
    "Low",
    "Medium",
    "High",
    "Critical",
}


def normalize_id(value: object) -> str:
    text = str(value).strip()

    if not text:
        return ""

    if re.fullmatch(r"\d+\.0+", text):
        return text.split(".")[0]

    if re.fullmatch(r"\d+", text):
        return text

    try:
        number = float(text)

        if number.is_integer():
            return str(int(number))

    except ValueError:
        pass

    return text


def clean_text(text: str) -> str:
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


def load_training_data() -> pd.DataFrame:
    if not ISSUES_PATH.exists():
        raise FileNotFoundError(
            f"Missing dataset file: {ISSUES_PATH}"
        )

    if not UTTERANCES_PATH.exists():
        raise FileNotFoundError(
            f"Missing dataset file: {UTTERANCES_PATH}"
        )

    issues = pd.read_csv(
        ISSUES_PATH,
        usecols=[
            "issue_num",
            "issue_priority",
        ],
    )

    utterances = pd.read_csv(
        UTTERANCES_PATH,
        usecols=[
            "issueid",
            "author_role",
            "actionbody",
        ],
    )

    issues["ticket_key"] = issues[
        "issue_num"
    ].map(normalize_id)

    utterances["ticket_key"] = utterances[
        "issueid"
    ].map(normalize_id)

    reporter = utterances[
        utterances["author_role"]
        .fillna("")
        .str.lower()
        .eq("reporter")
    ].copy()

    reporter["actionbody"] = (
        reporter["actionbody"]
        .fillna("")
        .astype(str)
        .str.replace(
            r"\s+",
            " ",
            regex=True,
        )
        .str.strip()
    )

    reporter = reporter[
        reporter["actionbody"].str.len() > 0
    ]

    grouped = (
        reporter
        .groupby(
            "ticket_key",
            sort=False,
        )["actionbody"]
        .agg(" ".join)
        .reset_index(
            name="reporter_text"
        )
    )

    usable = grouped.merge(
        issues[
            [
                "ticket_key",
                "issue_priority",
            ]
        ],
        on="ticket_key",
        how="inner",
    )

    usable["label_raw"] = (
        usable["issue_priority"]
        .fillna("")
        .astype(str)
        .str.strip()
        .str.lower()
    )

    # Common priority names are normalized here.
    label_map = {
        "low": "Low",
        "lowest": "Low",
        "minor": "Low",
        "trivial": "Low",
        "medium": "Medium",
        "normal": "Medium",
        "moderate": "Medium",
        "major": "High",
        "high": "High",
        "urgent": "High",
        "critical": "Critical",
        "blocker": "Critical",
        "highest": "Critical",
    }

    usable["label"] = usable[
        "label_raw"
    ].map(label_map)

    usable["text"] = usable[
        "reporter_text"
    ].map(clean_text)

    usable = usable[
        usable["text"].str.len() > 0
    ]

    usable = usable[
        usable["label"].isin(
            TARGET_LABELS
        )
    ]

    return usable


def main() -> None:
    data = load_training_data()

    if data.empty:
        raise ValueError(
            "No usable labeled tickets were found after joining "
            "issues.csv and sample_utterances.csv."
        )

    class_counts = data["label"].value_counts()

    print("\n=== TRAINING DATA ===")
    print(f"Usable tickets: {len(data):,}")
    print("\nClass distribution:")
    print(class_counts.to_string())

    missing_classes = sorted(
        TARGET_LABELS
        - set(class_counts.index)
    )

    if missing_classes:
        raise ValueError(
            "The dataset does not provide all four target classes "
            "after normalization. Missing: "
            + ", ".join(missing_classes)
            + ". Run inspect_training_data.py and review the raw "
            "priority values before training."
        )

    if class_counts.min() < 2:
        raise ValueError(
            "Every severity class needs at least two tickets "
            "for a stratified train/test split."
        )

    X_train, X_test, y_train, y_test = (
        train_test_split(
            data["text"],
            data["label"],
            test_size=0.20,
            random_state=42,
            stratify=data["label"],
        )
    )

    model = Pipeline(
        [
            (
                "tfidf",
                TfidfVectorizer(
                    lowercase=False,
                    ngram_range=(1, 2),
                    min_df=2,
                    max_features=20000,
                    sublinear_tf=True,
                ),
            ),
            (
                "classifier",
                LogisticRegression(
                    max_iter=2000,
                    class_weight="balanced",
                    random_state=42,
                ),
            ),
        ]
    )

    print("\nTraining model...")
    model.fit(
        X_train,
        y_train,
    )

    y_pred = model.predict(
        X_test
    )

    labels = [
        "Low",
        "Medium",
        "High",
        "Critical",
    ]

    report = classification_report(
        y_test,
        y_pred,
        labels=labels,
        output_dict=True,
        zero_division=0,
    )

    evaluation = {
        "dataset": [
            ISSUES_PATH.name,
            UTTERANCES_PATH.name,
        ],
        "rowsUsed": int(len(data)),
        "trainRows": int(len(X_train)),
        "testRows": int(len(X_test)),
        "classCounts": {
            key: int(value)
            for key, value
            in class_counts.items()
        },
        "accuracy": float(
            accuracy_score(
                y_test,
                y_pred,
            )
        ),
        "macroF1": float(
            f1_score(
                y_test,
                y_pred,
                labels=labels,
                average="macro",
                zero_division=0,
            )
        ),
        "classificationReport": report,
        "confusionMatrix": confusion_matrix(
            y_test,
            y_pred,
            labels=labels,
        ).tolist(),
        "modelVersion": "tfidf-logistic-regression-v1",
        "trainingNotes": [
            "One training row represents one ticket.",
            "Only reporter utterances were used as model input.",
            "Helpdesk/agent replies were excluded to reduce information leakage.",
            "The ticket priority from issues.csv is the training label.",
            "Ticket identifiers, URLs and email addresses are removed from text.",
            "Evaluation describes this dataset and split only; it is not a guarantee of production accuracy.",
        ],
    }

    MODEL_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    joblib.dump(
        model,
        MODEL_PATH,
    )

    REPORT_PATH.write_text(
        json.dumps(
            evaluation,
            indent=2,
        ),
        encoding="utf-8",
    )

    print("\n=== EVALUATION ===")
    print(
        f"Accuracy: {evaluation['accuracy']:.4f}"
    )
    print(
        f"Macro F1: {evaluation['macroF1']:.4f}"
    )
    print(
        f"Model saved to: {MODEL_PATH}"
    )
    print(
        f"Report saved to: {REPORT_PATH}"
    )


if __name__ == "__main__":
    main()
