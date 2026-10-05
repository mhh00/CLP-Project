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
DATA_PATH = BASE_DIR / "data" / "customer_support_tickets.csv"
MODEL_DIR = BASE_DIR / "models"
MODEL_PATH = MODEL_DIR / "severity_model.joblib"
REPORT_PATH = MODEL_DIR / "training_report.json"

REQUIRED_SEVERITIES = {
    "Low",
    "Medium",
    "High",
    "Critical",
}


def normalize_column_names(
    columns: list[str],
) -> dict[str, str]:
    normalized = {}

    for column in columns:
        key = re.sub(
            r"[^a-z0-9]+",
            "_",
            str(column).strip().lower(),
        ).strip("_")
        normalized[key] = column

    return normalized


def find_column(
    columns: dict[str, str],
    candidates: list[str],
) -> str | None:
    for candidate in candidates:
        if candidate in columns:
            return columns[candidate]
    return None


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


def main() -> None:
    if not DATA_PATH.exists():
        raise FileNotFoundError(
            "Dataset not found. Put the CSV at: "
            f"{DATA_PATH}"
        )

    df = pd.read_csv(DATA_PATH)

    columns = normalize_column_names(list(df.columns))

    title_column = find_column(
        columns,
        ["ticket_subject", "subject", "title"],
    )

    description_column = find_column(
        columns,
        ["ticket_description", "description", "body", "ticket_body"],
    )

    priority_column = find_column(
        columns,
        ["ticket_priority", "priority", "severity"],
    )

    missing = []

    if not title_column:
        missing.append("ticket subject/title")

    if not description_column:
        missing.append("ticket description/body")

    if not priority_column:
        missing.append("ticket priority/severity")

    if missing:
        raise ValueError(
            "Dataset is missing required columns: "
            + ", ".join(missing)
        )

    work = df[
        [title_column, description_column, priority_column]
    ].copy()

    work["text"] = (
        work[title_column].fillna("").astype(str)
        + "\n"
        + work[description_column].fillna("").astype(str)
    ).map(clean_text)

    work["label"] = (
        work[priority_column]
        .fillna("")
        .astype(str)
        .str.strip()
        .str.lower()
        .str.capitalize()
    )

    work = work[work["text"].str.len() > 0]
    work = work[work["label"].isin(REQUIRED_SEVERITIES)]

    class_counts = work["label"].value_counts()

    missing_classes = sorted(
        REQUIRED_SEVERITIES - set(class_counts.index)
    )

    if missing_classes:
        raise ValueError(
            "The dataset does not contain all four severity labels. "
            "Missing: " + ", ".join(missing_classes)
        )

    if class_counts.min() < 2:
        raise ValueError(
            "Each severity class needs at least two examples."
        )

    X_train, X_test, y_train, y_test = train_test_split(
        work["text"],
        work["label"],
        test_size=0.20,
        random_state=42,
        stratify=work["label"],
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

    model.fit(X_train, y_train)

    y_pred = model.predict(X_test)

    labels = ["Low", "Medium", "High", "Critical"]

    report = classification_report(
        y_test,
        y_pred,
        labels=labels,
        output_dict=True,
        zero_division=0,
    )

    evaluation = {
        "dataset": DATA_PATH.name,
        "rowsUsed": int(len(work)),
        "trainRows": int(len(X_train)),
        "testRows": int(len(X_test)),
        "classCounts": {
            key: int(value)
            for key, value in class_counts.items()
        },
        "accuracy": float(
            accuracy_score(y_test, y_pred)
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
            "Only ticket subject and description were used.",
            "Customer names, email addresses, URLs and ticket identifiers were removed before training.",
            "The raw dataset should remain outside GitHub.",
            "Evaluation results describe this dataset and split; they are not a guarantee of production accuracy.",
        ],
    }

    MODEL_DIR.mkdir(parents=True, exist_ok=True)

    joblib.dump(model, MODEL_PATH)

    REPORT_PATH.write_text(
        json.dumps(evaluation, indent=2),
        encoding="utf-8",
    )

    print(f"Trained on {len(work)} tickets.")
    print(f"Accuracy: {evaluation['accuracy']:.4f}")
    print(f"Macro F1: {evaluation['macroF1']:.4f}")
    print(f"Model saved to: {MODEL_PATH}")
    print(f"Report saved to: {REPORT_PATH}")


if __name__ == "__main__":
    main()
