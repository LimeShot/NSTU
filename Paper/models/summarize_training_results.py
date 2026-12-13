import argparse
import json
from pathlib import Path
from typing import Any

import pandas as pd


LABELS = ["neutral", "positive", "negative"]


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def collect_results(input_dir: Path) -> pd.DataFrame:
    rows = []

    for results_path in sorted(input_dir.glob("*/results.csv")):
        run_dir = results_path.parent
        config_path = run_dir / "run_config.json"
        config = read_json(config_path) if config_path.exists() else {}
        df = pd.read_csv(results_path)

        for _, row in df.iterrows():
            item = row.to_dict()
            item["run"] = run_dir.name
            item["synthetic_label_source"] = config.get("synthetic_label_source") or "original"
            item["relabel_min_confidence"] = config.get("relabel_min_confidence")
            item["topup_extra_per_label"] = config.get("topup_extra_per_label")
            item["epochs"] = config.get("epochs")
            item["max_length"] = config.get("max_length")
            item["learning_rate"] = config.get("learning_rate")
            item["batch_size"] = config.get("batch_size")
            item["gradient_accumulation_steps"] = config.get("gradient_accumulation_steps")
            rows.append(item)

    if not rows:
        return pd.DataFrame()

    combined = pd.DataFrame(rows)
    baseline = combined.loc[
        combined["scenario"].eq("real") & combined["test_macro_f1"].notna(),
        "test_macro_f1",
    ]
    if not baseline.empty:
        combined["delta_vs_best_real"] = combined["test_macro_f1"] - baseline.max()

    return combined.sort_values("test_macro_f1", ascending=False, na_position="last")


def collect_per_class(input_dir: Path) -> pd.DataFrame:
    rows = []

    for report_path in sorted(input_dir.glob("*/*/reports/classification_report_test.json")):
        run = report_path.parts[-4]
        scenario = report_path.parts[-3]
        report = read_json(report_path)

        for label in LABELS:
            if label not in report:
                continue

            metrics = report[label]
            rows.append(
                {
                    "run": run,
                    "scenario": scenario,
                    "label": label,
                    "precision": metrics["precision"],
                    "recall": metrics["recall"],
                    "f1": metrics["f1-score"],
                    "support": metrics["support"],
                }
            )

    return pd.DataFrame(rows)


def collect_relabeling(input_dir: Path) -> pd.DataFrame:
    rows = []

    for summary_path in sorted(input_dir.glob("*/relabeling/*_summary.json")):
        if summary_path.name == "summary.json":
            continue

        data = read_json(summary_path)
        rows.append(
            {
                "run": summary_path.parts[-3],
                "dataset": data.get("dataset"),
                "before_count": data.get("before_count"),
                "after_confidence_filter_count": data.get("after_confidence_filter_count"),
                "min_confidence": data.get("min_confidence"),
                "teacher_label_counts": json.dumps(
                    data.get("teacher_label_counts"),
                    ensure_ascii=False,
                ),
                "changed_label_share": data.get("changed_label_share"),
                "mean_confidence": data.get("mean_confidence"),
                "median_confidence": data.get("median_confidence"),
            }
        )

    return pd.DataFrame(rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", type=Path, default=Path("model_training_results"))
    parser.add_argument("--output-dir", type=Path, default=Path("model_training_results/analysis"))
    args = parser.parse_args()

    args.output_dir.mkdir(parents=True, exist_ok=True)

    combined = collect_results(args.input_dir)
    per_class = collect_per_class(args.input_dir)
    relabeling = collect_relabeling(args.input_dir)

    if not combined.empty:
        combined.to_csv(args.output_dir / "combined_results.csv", index=False, encoding="utf-8-sig")
        columns = [
            "run",
            "scenario",
            "train_size",
            "test_macro_f1",
            "test_weighted_f1",
            "test_accuracy",
            "delta_vs_best_real",
        ]
        columns = [column for column in columns if column in combined.columns]
        print(combined[columns].round(4).to_string(index=False))

    if not per_class.empty:
        per_class.to_csv(args.output_dir / "per_class_results.csv", index=False, encoding="utf-8-sig")

    if not relabeling.empty:
        relabeling.to_csv(args.output_dir / "relabeling_summary.csv", index=False, encoding="utf-8-sig")

    print(f"Saved summaries to: {args.output_dir}")


if __name__ == "__main__":
    main()
