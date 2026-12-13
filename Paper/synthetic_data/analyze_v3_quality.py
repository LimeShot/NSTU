import argparse
import json
import math
import re
from collections import Counter
from itertools import combinations
from pathlib import Path
from typing import Any

import pandas as pd

from generating.config import ATTRIBUTES, SUBTOPICS


LABELS = {"positive", "neutral", "negative"}
LABEL_MAP = {
    0: "neutral",
    1: "positive",
    2: "negative",
    "0": "neutral",
    "1": "positive",
    "2": "negative",
}
ATTR_COLUMNS = [
    "subtopic",
    "platform",
    "age_demographic",
    "region_context",
    "formality",
    "mention_style",
]
META_COLUMNS = [
    "generation_mode",
    "prompt_version",
    "generator_provider",
    "generator_model",
]


def normalize_spaces(text: str) -> str:
    return " ".join(str(text).strip().split())


def normalize_for_duplicate_check(text: str) -> str:
    text = str(text).lower()
    text = re.sub(r"https?://\S+", " URL ", text)
    text = re.sub(r"@\w+", " USER ", text)
    text = re.sub(r"#\w+", " HASHTAG ", text)
    text = re.sub(r"[^\w\sёа-яА-Я-]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def tokenize(text: str) -> list[str]:
    return re.findall(r"[а-яёa-z0-9]+", str(text).lower())


def read_records(path: Path) -> list[dict[str, Any]]:
    rows = []

    with path.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            line = line.strip()
            if not line:
                continue

            try:
                item = json.loads(line)
            except json.JSONDecodeError as error:
                rows.append(
                    {
                        "_invalid_json": True,
                        "_line_number": line_number,
                        "_json_error": str(error),
                    }
                )
                continue

            if isinstance(item, dict):
                item["_line_number"] = line_number
                rows.append(item)
            else:
                rows.append(
                    {
                        "_invalid_json": True,
                        "_line_number": line_number,
                        "_json_error": f"Expected object, got {type(item).__name__}",
                    }
                )

    return rows


def extract_context_text(context: Any) -> str:
    if isinstance(context, dict):
        return str(context.get("text", ""))

    return ""


def normalize_label(label: Any) -> str:
    return LABEL_MAP.get(label, str(label))


def to_frame(path: Path) -> pd.DataFrame:
    df = pd.DataFrame(read_records(path))

    for column in ["text", "label", *ATTR_COLUMNS, *META_COLUMNS]:
        if column not in df.columns:
            df[column] = None

    if "context" in df.columns:
        missing_text = df["text"].isna() | (df["text"].astype(str).str.len() == 0)
        df.loc[missing_text, "text"] = df.loc[missing_text, "context"].map(extract_context_text)

    df["text"] = df["text"].fillna("").map(normalize_spaces)
    df["label"] = df["label"].fillna("").map(normalize_label)
    df["normalized_text"] = df["text"].map(normalize_for_duplicate_check)
    df["word_count"] = df["text"].map(lambda value: len(tokenize(value)))
    df["char_count"] = df["text"].map(len)

    return df


def pass_fail(condition: bool) -> str:
    return "pass" if condition else "fail"


def add_check(
    rows: list[dict[str, Any]],
    dataset: str,
    test: str,
    passed: bool,
    value: Any,
    details: str = "",
) -> None:
    rows.append(
        {
            "dataset": dataset,
            "test": test,
            "status": pass_fail(passed),
            "value": value,
            "details": details,
        }
    )


def duplicate_count(values: pd.Series) -> int:
    counts = values.value_counts()
    return int((counts[counts > 1] - 1).sum())


def attribute_distribution(dataset: str, df: pd.DataFrame) -> list[dict[str, Any]]:
    rows = []

    for column in ATTR_COLUMNS:
        counts = df[column].fillna("<null>").value_counts(dropna=False)
        total = int(counts.sum())
        min_count = int(counts.min()) if len(counts) else 0
        max_count = int(counts.max()) if len(counts) else 0

        for value, count in counts.items():
            rows.append(
                {
                    "dataset": dataset,
                    "attribute": column,
                    "value": value,
                    "count": int(count),
                    "share": float(count / total) if total else 0.0,
                    "attribute_imbalance_ratio": (
                        float(max_count / min_count) if min_count else math.inf
                    ),
                }
            )

    return rows


def cramers_v(df: pd.DataFrame, attribute: str) -> float:
    table = pd.crosstab(df[attribute], df["label"])
    if table.empty or min(table.shape) < 2:
        return 0.0

    observed = table.to_numpy(dtype=float)
    total = observed.sum()
    if total == 0:
        return 0.0

    row_sums = observed.sum(axis=1, keepdims=True)
    col_sums = observed.sum(axis=0, keepdims=True)
    expected = row_sums @ col_sums / total

    chi2_terms = (observed - expected) ** 2 / expected
    chi2_terms[~pd.notna(chi2_terms)] = 0.0
    chi2 = chi2_terms.sum()

    phi2 = chi2 / total
    r, k = observed.shape
    return float(math.sqrt(phi2 / min(k - 1, r - 1)))


def top_ngrams(dataset: str, df: pd.DataFrame, n: int, limit: int) -> list[dict[str, Any]]:
    counter: Counter[tuple[str, ...]] = Counter()

    for text in df["text"]:
        tokens = tokenize(text)
        counter.update(tuple(tokens[index : index + n]) for index in range(len(tokens) - n + 1))

    total = sum(counter.values())

    return [
        {
            "dataset": dataset,
            "n": n,
            "ngram": " ".join(ngram),
            "count": int(count),
            "share": float(count / total) if total else 0.0,
        }
        for ngram, count in counter.most_common(limit)
    ]


def style_marker_stats(dataset: str, df: pd.DataFrame) -> dict[str, Any]:
    texts = df["text"].tolist()
    total = len(df)

    def share(pattern: str) -> float:
        if not total:
            return 0.0
        regex = re.compile(pattern)
        return float(sum(bool(regex.search(text)) for text in texts) / total)

    def emoji_or_emoticon_share() -> float:
        if not total:
            return 0.0

        emoticon_regex = re.compile(r"[:;=8xX][\-']?[)(DPp/\\]|[)(][:\-;=8]")

        def has_marker(text: str) -> bool:
            return bool(emoticon_regex.search(text)) or any(
                0x1F300 <= ord(char) <= 0x1FAFF for char in text
            )

        return float(sum(has_marker(text) for text in texts) / total)

    return {
        "dataset": dataset,
        "mention_share": share(r"@\w+"),
        "hashtag_share": share(r"#\w+"),
        "url_share": share(r"https?://\S+"),
        "emoji_or_emoticon_share": emoji_or_emoticon_share(),
        "question_share": share(r"\?"),
        "exclamation_share": share(r"!"),
    }


def overlap_rows(datasets: dict[str, pd.DataFrame]) -> list[dict[str, Any]]:
    rows = []

    for left_name, right_name in combinations(datasets, 2):
        left = set(datasets[left_name]["normalized_text"])
        right = set(datasets[right_name]["normalized_text"])
        left.discard("")
        right.discard("")
        overlap = left & right
        denominator = min(len(left), len(right))

        rows.append(
            {
                "left_dataset": left_name,
                "right_dataset": right_name,
                "normalized_overlap_count": len(overlap),
                "normalized_overlap_share_of_smaller": (
                    float(len(overlap) / denominator) if denominator else 0.0
                ),
            }
        )

    return rows


def build_checks(name: str, df: pd.DataFrame, expected_mode: str | None) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    invalid_json_count = int(df.get("_invalid_json", pd.Series(dtype=bool)).fillna(False).sum())
    label_counts = df["label"].value_counts().to_dict()

    add_check(rows, name, "valid_json_lines", invalid_json_count == 0, invalid_json_count)
    add_check(rows, name, "non_empty_text", bool((df["text"].str.len() > 0).all()), int((df["text"].str.len() == 0).sum()))
    add_check(rows, name, "known_labels", set(label_counts).issubset(LABELS), sorted(label_counts))
    add_check(rows, name, "balanced_labels", len(set(label_counts.values())) == 1, label_counts)
    add_check(rows, name, "no_normalized_duplicates", duplicate_count(df["normalized_text"]) == 0, duplicate_count(df["normalized_text"]))
    add_check(rows, name, "length_15_40_words", bool(df["word_count"].between(15, 40).all()), int((~df["word_count"].between(15, 40)).sum()))

    if expected_mode is not None:
        mode_counts = df["generation_mode"].value_counts(dropna=False).to_dict()
        add_check(rows, name, f"generation_mode_{expected_mode}", set(mode_counts) == {expected_mode}, mode_counts)

    if expected_mode == "basic":
        null_counts = {column: int(df[column].notna().sum()) for column in ATTR_COLUMNS}
        add_check(rows, name, "basic_attributes_are_empty", all(value == 0 for value in null_counts.values()), null_counts)

    if expected_mode == "attr":
        for column in ATTR_COLUMNS:
            if column == "subtopic":
                allowed = set(SUBTOPICS)
            else:
                allowed = set(ATTRIBUTES[column])
            values = set(df[column].dropna())
            missing_count = int(df[column].isna().sum())
            unexpected = sorted(values - allowed)

            add_check(rows, name, f"{column}_present", missing_count == 0, missing_count)
            add_check(rows, name, f"{column}_allowed_values", not unexpected, unexpected)

        for column in ATTR_COLUMNS:
            value = cramers_v(df, column)
            add_check(rows, name, f"{column}_label_cramers_v", value < 0.1, round(value, 4), "Lower means weaker attribute-label association.")

    return rows


def write_summary(
    output_dir: Path,
    metrics_df: pd.DataFrame,
    checks_df: pd.DataFrame,
    overlaps_df: pd.DataFrame,
    style_df: pd.DataFrame,
) -> None:
    failed = checks_df[checks_df["status"] == "fail"]

    def markdown_table(df: pd.DataFrame) -> str:
        if df.empty:
            return ""

        string_df = df.copy().astype(str)
        headers = list(string_df.columns)
        lines = [
            "| " + " | ".join(headers) + " |",
            "| " + " | ".join(["---"] * len(headers)) + " |",
        ]

        for _, row in string_df.iterrows():
            values = [value.replace("|", "\\|").replace("\n", " ") for value in row.tolist()]
            lines.append("| " + " | ".join(values) + " |")

        return "\n".join(lines)

    lines = [
        "# V3 dataset quality report",
        "",
        "## Files",
        "",
        "- `dataset_metrics.csv`: global diversity metrics from `evaluate_datasets.py`.",
        "- `class_metrics.csv`: per-label diversity metrics from `evaluate_datasets.py`.",
        "- `sanity_checks.csv`: schema, labels, duplicates, length and attribute checks.",
        "- `attribute_distribution.csv`: attribute coverage for attributed generation.",
        "- `overlap_report.csv`: normalized text overlap between datasets.",
        "- `style_markers.csv`: social-media marker shares.",
        "- `top_ngrams.csv`: most frequent 2-grams and 3-grams.",
        "",
        "## Main metrics",
        "",
        markdown_table(metrics_df),
        "",
        "## Failed checks",
        "",
        markdown_table(failed) if not failed.empty else "No failed checks.",
        "",
        "## Normalized overlaps",
        "",
        markdown_table(overlaps_df),
        "",
        "## Style markers",
        "",
        markdown_table(style_df),
        "",
    ]

    (output_dir / "summary.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--basic", type=Path, default=Path("data/synthetic_basic_openrouter_v3.json"))
    parser.add_argument("--attr", type=Path, default=Path("data/synthetic_attr_openrouter_v3.json"))
    parser.add_argument("--train", type=Path, default=Path("data/train.jsonl"))
    parser.add_argument("--test", type=Path, default=Path("data/test.jsonl"))
    parser.add_argument("--metrics", type=Path, default=Path("reports/v3_eval/dataset_metrics.csv"))
    parser.add_argument("--class-metrics", type=Path, default=Path("reports/v3_eval/class_metrics.csv"))
    parser.add_argument("--output-dir", type=Path, default=Path("reports/v3_quality"))
    parser.add_argument("--top-ngram-limit", type=int, default=25)
    args = parser.parse_args()

    args.output_dir.mkdir(parents=True, exist_ok=True)

    datasets = {
        "basic_v3": to_frame(args.basic),
        "attr_v3": to_frame(args.attr),
        "real_train": to_frame(args.train),
        "real_test": to_frame(args.test),
    }

    checks = []
    checks.extend(build_checks("basic_v3", datasets["basic_v3"], "basic"))
    checks.extend(build_checks("attr_v3", datasets["attr_v3"], "attr"))
    checks.extend(build_checks("real_train", datasets["real_train"], None))
    checks.extend(build_checks("real_test", datasets["real_test"], None))

    checks_df = pd.DataFrame(checks)
    checks_df.to_csv(args.output_dir / "sanity_checks.csv", index=False, encoding="utf-8-sig")

    attr_rows = attribute_distribution("attr_v3", datasets["attr_v3"])
    attr_df = pd.DataFrame(attr_rows)
    attr_df.to_csv(args.output_dir / "attribute_distribution.csv", index=False, encoding="utf-8-sig")

    overlaps_df = pd.DataFrame(overlap_rows(datasets))
    overlaps_df.to_csv(args.output_dir / "overlap_report.csv", index=False, encoding="utf-8-sig")

    style_df = pd.DataFrame([style_marker_stats(name, df) for name, df in datasets.items()])
    style_df.to_csv(args.output_dir / "style_markers.csv", index=False, encoding="utf-8-sig")

    top_rows = []
    for name, df in datasets.items():
        top_rows.extend(top_ngrams(name, df, n=2, limit=args.top_ngram_limit))
        top_rows.extend(top_ngrams(name, df, n=3, limit=args.top_ngram_limit))

    pd.DataFrame(top_rows).to_csv(args.output_dir / "top_ngrams.csv", index=False, encoding="utf-8-sig")

    length_violations = pd.concat(
        [
            df.loc[~df["word_count"].between(15, 40), ["_line_number", "text", "label", "word_count"]].assign(dataset=name)
            for name, df in datasets.items()
        ],
        ignore_index=True,
    )
    length_violations.to_csv(args.output_dir / "length_violations.csv", index=False, encoding="utf-8-sig")

    metrics_df = pd.read_csv(args.metrics)
    metrics_df.to_csv(args.output_dir / "dataset_metrics.csv", index=False, encoding="utf-8-sig")

    class_metrics_df = pd.read_csv(args.class_metrics)
    class_metrics_df.to_csv(args.output_dir / "class_metrics.csv", index=False, encoding="utf-8-sig")

    write_summary(args.output_dir, metrics_df, checks_df, overlaps_df, style_df)

    print(f"Quality report: {args.output_dir / 'summary.md'}")
    print(f"Failed checks: {len(checks_df[checks_df['status'] == 'fail'])}")


if __name__ == "__main__":
    main()
