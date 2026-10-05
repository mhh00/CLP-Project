from __future__ import annotations

from pathlib import Path
import re

import pandas as pd


BASE_DIR = Path(__file__).resolve().parent
ISSUES_PATH = BASE_DIR / "data" / "issues.csv"
UTTERANCES_PATH = BASE_DIR / "data" / "sample_utterances.csv"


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


def main() -> None:
    if not ISSUES_PATH.exists():
        raise FileNotFoundError(
            f"Missing: {ISSUES_PATH}"
        )

    if not UTTERANCES_PATH.exists():
        raise FileNotFoundError(
            f"Missing: {UTTERANCES_PATH}"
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

    print("\n=== RAW PRIORITY VALUES ===")

    print(
        issues["issue_priority"]
        .fillna("")
        .astype(str)
        .str.strip()
        .value_counts(dropna=False)
        .to_string()
    )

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

    usable = usable[
        usable["issue_priority"].notna()
        & usable["reporter_text"].str.len().gt(0)
    ]

    print("\n=== DATASET RELATIONSHIP ===")

    print(
        f"All issue rows: {len(issues):,}"
    )

    print(
        f"All utterance rows: {len(utterances):,}"
    )

    print(
        f"Reporter utterance rows: {len(reporter):,}"
    )

    print(
        f"Tickets with reporter text: {len(grouped):,}"
    )

    print(
        f"Usable labeled tickets after join: {len(usable):,}"
    )

    print("\n=== PRIORITIES AMONG USABLE TICKETS ===")

    print(
        usable["issue_priority"]
        .astype(str)
        .str.strip()
        .value_counts(dropna=False)
        .to_string()
    )

    print("\n=== SAMPLE COMBINED TICKETS ===")

    print(
        usable[
            [
                "ticket_key",
                "issue_priority",
                "reporter_text",
            ]
        ]
        .head(5)
        .to_string(index=False)
    )


if __name__ == "__main__":
    main()
