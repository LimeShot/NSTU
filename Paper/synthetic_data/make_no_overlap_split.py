import argparse
import json
import re
import shutil
from collections import Counter
from pathlib import Path
from typing import Any


LABEL_MAP = {
    0: "neutral",
    1: "positive",
    2: "negative",
    "0": "neutral",
    "1": "positive",
    "2": "negative",
}


def normalize_spaces(text: Any) -> str:
    return " ".join(str(text).strip().split())


def normalize_for_duplicate_check(text: Any) -> str:
    text = str(text).lower()
    text = re.sub(r"https?://\S+", " URL ", text)
    text = re.sub(r"@\w+", " USER ", text)
    text = re.sub(r"#\w+", " HASHTAG ", text)
    text = re.sub(r"[^\w\sёа-яА-Я-]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def extract_context_text(context: Any) -> str:
    if isinstance(context, dict):
        return str(context.get("text", ""))

    return ""


def extract_text(item: dict[str, Any]) -> str:
    if "text" in item and item["text"] is not None:
        return normalize_spaces(item["text"])

    return normalize_spaces(extract_context_text(item.get("context")))


def normalize_label(label: Any) -> str:
    return LABEL_MAP.get(label, str(label))


def read_jsonl_with_raw(path: Path) -> list[dict[str, Any]]:
    rows = []

    with path.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            raw_line = line.rstrip("\n")
            if not raw_line.strip():
                continue

            item = json.loads(raw_line)
            if not isinstance(item, dict):
                raise ValueError(f"{path}:{line_number} expected JSON object")

            text = extract_text(item)
            normalized_text = normalize_for_duplicate_check(text)

            rows.append(
                {
                    "line_number": line_number,
                    "raw_line": raw_line,
                    "item": item,
                    "text": text,
                    "normalized_text": normalized_text,
                    "label": normalize_label(item.get("label")),
                }
            )

    return rows


def label_counts(rows: list[dict[str, Any]]) -> dict[str, int]:
    return dict(Counter(row["label"] for row in rows))


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", encoding="utf-8") as file:
        for row in rows:
            file.write(row["raw_line"])
            file.write("\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--train", type=Path, default=Path("data/train.jsonl"))
    parser.add_argument("--test", type=Path, default=Path("data/test.jsonl"))
    parser.add_argument(
        "--output-train",
        type=Path,
        default=Path("data/train_no_test_overlap.jsonl"),
    )
    parser.add_argument(
        "--output-test",
        type=Path,
        default=Path("data/test_no_train_overlap.jsonl"),
    )
    parser.add_argument(
        "--report",
        type=Path,
        default=Path("reports/no_overlap_split/summary.json"),
    )
    args = parser.parse_args()

    train_rows = read_jsonl_with_raw(args.train)
    test_rows = read_jsonl_with_raw(args.test)

    test_normalized = {
        row["normalized_text"]
        for row in test_rows
        if row["normalized_text"]
    }
    train_normalized = {
        row["normalized_text"]
        for row in train_rows
        if row["normalized_text"]
    }
    overlapping_normalized = train_normalized.intersection(test_normalized)

    kept_train_rows = [
        row
        for row in train_rows
        if row["normalized_text"] not in overlapping_normalized
    ]
    removed_train_rows = [
        row
        for row in train_rows
        if row["normalized_text"] in overlapping_normalized
    ]

    write_jsonl(args.output_train, kept_train_rows)
    args.output_test.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(args.test, args.output_test)

    report = {
        "input_train": str(args.train),
        "input_test": str(args.test),
        "output_train": str(args.output_train),
        "output_test": str(args.output_test),
        "train_original_rows": len(train_rows),
        "test_original_rows": len(test_rows),
        "train_kept_rows": len(kept_train_rows),
        "train_removed_rows": len(removed_train_rows),
        "test_rows": len(test_rows),
        "unique_normalized_overlap_count": len(overlapping_normalized),
        "train_original_label_counts": label_counts(train_rows),
        "train_kept_label_counts": label_counts(kept_train_rows),
        "train_removed_label_counts": label_counts(removed_train_rows),
        "test_label_counts": label_counts(test_rows),
        "post_filter_overlap_count": len(
            {
                row["normalized_text"]
                for row in kept_train_rows
                if row["normalized_text"]
            }.intersection(test_normalized)
        ),
    }

    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(f"Output train: {args.output_train}")
    print(f"Output test: {args.output_test}")
    print(f"Report: {args.report}")
    print(f"Removed train rows: {len(removed_train_rows)}")
    print(f"Post-filter overlap count: {report['post_filter_overlap_count']}")


if __name__ == "__main__":
    main()
