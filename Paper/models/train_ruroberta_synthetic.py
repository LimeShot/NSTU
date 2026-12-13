import argparse
import gc
import json
import random
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import torch
from datasets import Dataset
from sklearn.metrics import accuracy_score, classification_report, precision_recall_fscore_support
from sklearn.model_selection import train_test_split
from transformers import (
    AutoModelForSequenceClassification,
    AutoTokenizer,
    DataCollatorWithPadding,
    Trainer,
    TrainingArguments,
    set_seed,
)


LABEL_ID_TO_NAME = {
    0: "neutral",
    1: "positive",
    2: "negative",
}
LABEL_NAME_TO_ID = {value: key for key, value in LABEL_ID_TO_NAME.items()}
LABEL_NAME_TO_ID.update({"0": 0, "1": 1, "2": 2})

DEFAULT_MODEL = "ai-forever/ruRoberta-large"
DEFAULT_OUTPUT_DIR = Path("model_training_results") / "ruroberta_synthetic_aspect_v1"
DEFAULT_SCENARIOS = ["real", "attr_synth", "real_attr"]
SCENARIO_CHOICES = [
    "real",
    "real500",
    "basic_synth",
    "attr_synth",
    "real_basic",
    "real_attr",
    "real_basic_attr",
    "real_basic_balanced",
    "real_attr_balanced",
    "real_basic_topup",
    "real_attr_topup",
    "real_basic_attr_topup",
    "real500_attr_1to3",
]
BASIC_SCENARIOS = {
    "basic_synth",
    "real_basic",
    "real_basic_attr",
    "real_basic_balanced",
    "real_basic_topup",
    "real_basic_attr_topup",
}
ATTR_SCENARIOS = {
    "attr_synth",
    "real_attr",
    "real_basic_attr",
    "real_attr_balanced",
    "real_attr_topup",
    "real_basic_attr_topup",
    "real500_attr_1to3",
}
DATASET_COLUMNS = ["text", "aspect", "input_text", "label", "source_dataset"]


@dataclass
class Scenario:
    name: str
    train_df: pd.DataFrame
    validation_df: pd.DataFrame
    test_df: pd.DataFrame


def fix_seed(seed: int) -> None:
    set_seed(seed)
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)

    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def normalize_spaces(text: Any) -> str:
    return " ".join(str(text).strip().split())


def extract_context_text(context: Any) -> str:
    if isinstance(context, dict):
        return str(context.get("text", ""))

    return ""


def extract_item_text(item: dict[str, Any]) -> str:
    text = item.get("text")
    if text is None:
        text = extract_context_text(item.get("context"))

    return str(text) if text is not None else ""


def extract_aspect_text(text: str, aspect_data: Any) -> str:
    if not isinstance(aspect_data, dict):
        return ""

    aspect_text = aspect_data.get("text")
    if aspect_text:
        return normalize_spaces(aspect_text)

    spans = []
    for loc in aspect_data.get("aspect_loc") or []:
        try:
            start = int(loc["pos_start"])
            end = int(loc["pos_end"])
        except (KeyError, TypeError, ValueError):
            continue

        if 0 <= start < end <= len(text):
            spans.append(text[start:end])

    return normalize_spaces(" ".join(spans))


def make_input_text(text: str, aspect: str, use_aspect: bool) -> str:
    if not use_aspect:
        return text

    if not aspect:
        return text

    return f"Текст: {text}\nАспект: {aspect}"


def normalize_label(label: Any) -> int:
    if isinstance(label, str):
        label = label.strip().lower()

    if label in LABEL_ID_TO_NAME:
        return int(label)

    if label in LABEL_NAME_TO_ID:
        return LABEL_NAME_TO_ID[label]

    raise ValueError(f"Unknown label: {label!r}")


def softmax_np(logits: np.ndarray) -> np.ndarray:
    shifted = logits - logits.max(axis=-1, keepdims=True)
    exp_values = np.exp(shifted)
    return exp_values / exp_values.sum(axis=-1, keepdims=True)


def read_json_lines(path: Path) -> list[dict[str, Any]]:
    rows = []

    with path.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            line = line.strip()
            if not line:
                continue

            try:
                item = json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(f"{path}:{line_number} invalid JSON: {error}") from error

            if not isinstance(item, dict):
                raise ValueError(f"{path}:{line_number} expected object, got {type(item).__name__}")

            rows.append(item)

    return rows


def load_dataset(
    path: Path,
    dataset_name: str,
    use_aspect: bool,
    require_aspect: bool = False,
) -> pd.DataFrame:
    rows = []
    missing_aspect_count = 0

    for item in read_json_lines(path):
        text = extract_item_text(item)
        label = item.get("label")
        if text is None or label is None:
            continue

        text = normalize_spaces(text)
        if not text:
            continue

        aspect = extract_aspect_text(text, item.get("aspect"))
        if use_aspect and not aspect:
            missing_aspect_count += 1
            if require_aspect:
                continue

        rows.append(
            {
                "text": text,
                "aspect": aspect,
                "input_text": make_input_text(text, aspect, use_aspect=use_aspect),
                "label": normalize_label(label),
                "source_dataset": dataset_name,
            }
        )

    df = pd.DataFrame(rows)
    if df.empty:
        if use_aspect and require_aspect and missing_aspect_count:
            raise ValueError(
                f"{path} did not contain rows with aspect. "
                "Use an aspect-aware synthetic file or pass --text_only for the old baseline."
            )

        raise ValueError(f"{path} did not contain usable rows")

    if use_aspect and missing_aspect_count:
        message = (
            f"[WARN] {dataset_name}: {missing_aspect_count} rows without aspect; "
            "their input_text falls back to text only."
        )
        if require_aspect:
            message = (
                f"[WARN] {dataset_name}: skipped {missing_aspect_count} rows without aspect."
            )
        print(message)

    return df


def empty_dataset(dataset_name: str) -> pd.DataFrame:
    df = pd.DataFrame(columns=DATASET_COLUMNS)
    df["source_dataset"] = df["source_dataset"].astype(object)
    return df


def sample_per_label(df: pd.DataFrame, limit: int | None, seed: int) -> pd.DataFrame:
    if df.empty:
        return df

    if limit is None or limit <= 0:
        return df

    parts = []
    for _, group in df.groupby("label"):
        parts.append(group.sample(n=min(limit, len(group)), random_state=seed))

    return pd.concat(parts, ignore_index=True).sample(frac=1.0, random_state=seed).reset_index(drop=True)


def split_real_train(df: pd.DataFrame, val_size: float, seed: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    train_part, val_part = train_test_split(
        df,
        test_size=val_size,
        random_state=seed,
        stratify=df["label"],
    )

    return train_part.reset_index(drop=True), val_part.reset_index(drop=True)


def concat_train(*frames: pd.DataFrame, seed: int) -> pd.DataFrame:
    return (
        pd.concat(frames, ignore_index=True)
        .sample(frac=1.0, random_state=seed)
        .reset_index(drop=True)
    )


def select_balance_topup(
    real_train_part: pd.DataFrame,
    synthetic_df: pd.DataFrame,
    extra_per_label: int,
    seed: int,
) -> pd.DataFrame:
    if synthetic_df.empty:
        return synthetic_df.iloc[0:0].copy()

    real_counts = real_train_part["label"].value_counts().to_dict()
    target_count = max(real_counts.values()) + max(0, extra_per_label)
    parts = []

    for label in sorted(LABEL_ID_TO_NAME):
        needed = max(0, target_count - int(real_counts.get(label, 0)))
        if needed == 0:
            continue

        candidates = synthetic_df[synthetic_df["label"] == label]
        if candidates.empty:
            print(f"[WARN] No synthetic candidates for label {LABEL_ID_TO_NAME[label]}")
            continue

        sample_size = min(needed, len(candidates))
        parts.append(candidates.sample(n=sample_size, random_state=seed + label))

        if sample_size < needed:
            print(
                "[WARN] Not enough synthetic candidates for "
                f"{LABEL_ID_TO_NAME[label]}: needed={needed}, sampled={sample_size}"
            )

    if not parts:
        return synthetic_df.iloc[0:0].copy()

    return (
        pd.concat(parts, ignore_index=True)
        .sample(frac=1.0, random_state=seed)
        .reset_index(drop=True)
    )


def select_synthetic_ratio(
    real_limited: pd.DataFrame,
    synthetic_df: pd.DataFrame,
    synthetic_per_real: int,
    seed: int,
) -> pd.DataFrame:
    if synthetic_df.empty or real_limited.empty or synthetic_per_real <= 0:
        return synthetic_df.iloc[0:0].copy()

    parts = []
    real_counts = real_limited["label"].value_counts().to_dict()

    for label in sorted(LABEL_ID_TO_NAME):
        real_count = int(real_counts.get(label, 0))
        needed = real_count * synthetic_per_real
        if needed == 0:
            continue

        candidates = synthetic_df[synthetic_df["label"] == label]
        if candidates.empty:
            print(f"[WARN] No synthetic candidates for label {LABEL_ID_TO_NAME[label]}")
            continue

        sample_size = min(needed, len(candidates))
        parts.append(candidates.sample(n=sample_size, random_state=seed + label))

        if sample_size < needed:
            print(
                "[WARN] Not enough synthetic candidates for "
                f"{LABEL_ID_TO_NAME[label]}: needed={needed}, sampled={sample_size}"
            )

    if not parts:
        return synthetic_df.iloc[0:0].copy()

    return (
        pd.concat(parts, ignore_index=True)
        .sample(frac=1.0, random_state=seed)
        .reset_index(drop=True)
    )


def build_scenarios(
    real_train_part: pd.DataFrame,
    real_val: pd.DataFrame,
    real_test: pd.DataFrame,
    basic: pd.DataFrame,
    attr: pd.DataFrame,
    full_basic: pd.DataFrame,
    full_attr: pd.DataFrame,
    topup_extra_per_label: int,
    limited_real_per_label: int,
    synthetic_per_real: int,
    seed: int,
) -> dict[str, Scenario]:
    basic_balanced = select_balance_topup(real_train_part, basic, extra_per_label=0, seed=seed)
    attr_balanced = select_balance_topup(real_train_part, attr, extra_per_label=0, seed=seed)
    basic_topup = select_balance_topup(real_train_part, basic, extra_per_label=topup_extra_per_label, seed=seed)
    attr_topup = select_balance_topup(real_train_part, attr, extra_per_label=topup_extra_per_label, seed=seed)
    basic_attr = concat_train(basic, attr, seed=seed)
    basic_attr_topup = select_balance_topup(
        real_train_part,
        basic_attr,
        extra_per_label=topup_extra_per_label,
        seed=seed,
    )
    limited_real_train = sample_per_label(real_train_part, limited_real_per_label, seed)
    limited_attr = select_synthetic_ratio(
        real_limited=limited_real_train,
        synthetic_df=attr,
        synthetic_per_real=synthetic_per_real,
        seed=seed,
    )

    return {
        "real": Scenario("real", real_train_part, real_val, real_test),
        "real500": Scenario("real500", limited_real_train, real_val, real_test),
        "basic_synth": Scenario("basic_synth", full_basic, real_val, real_test),
        "attr_synth": Scenario("attr_synth", full_attr, real_val, real_test),
        "real_basic": Scenario(
            "real_basic",
            concat_train(real_train_part, full_basic, seed=seed),
            real_val,
            real_test,
        ),
        "real_attr": Scenario(
            "real_attr",
            concat_train(real_train_part, full_attr, seed=seed),
            real_val,
            real_test,
        ),
        "real_basic_attr": Scenario(
            "real_basic_attr",
            concat_train(real_train_part, full_basic, full_attr, seed=seed),
            real_val,
            real_test,
        ),
        "real_basic_balanced": Scenario(
            "real_basic_balanced",
            concat_train(real_train_part, basic_balanced, seed=seed),
            real_val,
            real_test,
        ),
        "real_attr_balanced": Scenario(
            "real_attr_balanced",
            concat_train(real_train_part, attr_balanced, seed=seed),
            real_val,
            real_test,
        ),
        "real_basic_topup": Scenario(
            "real_basic_topup",
            concat_train(real_train_part, basic_topup, seed=seed),
            real_val,
            real_test,
        ),
        "real_attr_topup": Scenario(
            "real_attr_topup",
            concat_train(real_train_part, attr_topup, seed=seed),
            real_val,
            real_test,
        ),
        "real_basic_attr_topup": Scenario(
            "real_basic_attr_topup",
            concat_train(real_train_part, basic_attr_topup, seed=seed),
            real_val,
            real_test,
        ),
        "real500_attr_1to3": Scenario(
            "real500_attr_1to3",
            concat_train(limited_real_train, limited_attr, seed=seed),
            real_val,
            real_test,
        ),
    }


def to_hf_dataset(df: pd.DataFrame) -> Dataset:
    return Dataset.from_pandas(df[["input_text", "label"]], preserve_index=False)


def build_compute_metrics():
    def compute_metrics(eval_pred):
        logits, labels = eval_pred
        predictions = np.argmax(logits, axis=-1)

        precision_macro, recall_macro, f1_macro, _ = precision_recall_fscore_support(
            labels,
            predictions,
            average="macro",
            zero_division=0,
        )
        precision_weighted, recall_weighted, f1_weighted, _ = precision_recall_fscore_support(
            labels,
            predictions,
            average="weighted",
            zero_division=0,
        )

        return {
            "accuracy": accuracy_score(labels, predictions),
            "macro_precision": precision_macro,
            "macro_recall": recall_macro,
            "macro_f1": f1_macro,
            "weighted_precision": precision_weighted,
            "weighted_recall": recall_weighted,
            "weighted_f1": f1_weighted,
        }

    return compute_metrics


def tokenize_dataset(dataset: Dataset, tokenizer, max_length: int) -> Dataset:
    def tokenize_batch(batch):
        return tokenizer(batch["input_text"], truncation=True, max_length=max_length)

    return dataset.map(tokenize_batch, batched=True)


def train_teacher_model(
    real_train_part: pd.DataFrame,
    real_val: pd.DataFrame,
    model_name: str,
    tokenizer,
    output_dir: Path,
    max_length: int,
    epochs: float,
    max_steps: int,
    batch_size: int,
    eval_batch_size: int,
    gradient_accumulation_steps: int,
    learning_rate: float,
    weight_decay: float,
    warmup_ratio: float,
    seed: int,
    fp16: bool,
    bf16: bool,
    gradient_checkpointing: bool,
    dataloader_num_workers: int,
):
    print("=" * 80)
    print("Training real-data teacher for synthetic relabeling")
    print(f"Teacher train labels: {summarize_labels(real_train_part)}")
    print("=" * 80)

    trainer_tmp_dir = output_dir / "_teacher_tmp"
    trainer_tmp_dir.mkdir(parents=True, exist_ok=True)

    train_dataset = tokenize_dataset(to_hf_dataset(real_train_part), tokenizer, max_length=max_length)
    validation_dataset = tokenize_dataset(to_hf_dataset(real_val), tokenizer, max_length=max_length)

    model = AutoModelForSequenceClassification.from_pretrained(
        model_name,
        num_labels=len(LABEL_ID_TO_NAME),
        id2label=LABEL_ID_TO_NAME,
        label2id=LABEL_NAME_TO_ID,
    )

    if gradient_checkpointing:
        model.gradient_checkpointing_enable()
        model.config.use_cache = False

    args = TrainingArguments(
        output_dir=str(trainer_tmp_dir),
        eval_strategy="epoch",
        save_strategy="no",
        logging_strategy="epoch",
        learning_rate=learning_rate,
        per_device_train_batch_size=batch_size,
        per_device_eval_batch_size=eval_batch_size,
        gradient_accumulation_steps=gradient_accumulation_steps,
        num_train_epochs=epochs,
        max_steps=max_steps,
        weight_decay=weight_decay,
        warmup_ratio=warmup_ratio,
        load_best_model_at_end=False,
        report_to="none",
        seed=seed,
        fp16=fp16,
        bf16=bf16,
        dataloader_num_workers=dataloader_num_workers,
        dataloader_pin_memory=torch.cuda.is_available(),
    )

    trainer = Trainer(
        model=model,
        args=args,
        train_dataset=train_dataset,
        eval_dataset=validation_dataset,
        processing_class=tokenizer,
        data_collator=DataCollatorWithPadding(tokenizer=tokenizer),
        compute_metrics=build_compute_metrics(),
    )

    trainer.train()
    teacher_metrics = trainer.evaluate(validation_dataset, metric_key_prefix="teacher_val")
    save_json(output_dir / "teacher_metrics.json", teacher_metrics)

    del trainer
    gc.collect()

    if torch.cuda.is_available():
        torch.cuda.empty_cache()

    shutil.rmtree(trainer_tmp_dir, ignore_errors=True)

    return model


def relabel_with_teacher(
    df: pd.DataFrame,
    dataset_name: str,
    model,
    tokenizer,
    output_dir: Path,
    max_length: int,
    eval_batch_size: int,
    seed: int,
    fp16: bool,
    bf16: bool,
    dataloader_num_workers: int,
    min_confidence: float,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    print(f"Relabeling {dataset_name} with teacher...")

    trainer_tmp_dir = output_dir / "_relabel_tmp" / dataset_name
    trainer_tmp_dir.mkdir(parents=True, exist_ok=True)

    tokenized_dataset = tokenize_dataset(to_hf_dataset(df), tokenizer, max_length=max_length)

    args = TrainingArguments(
        output_dir=str(trainer_tmp_dir),
        save_strategy="no",
        report_to="none",
        per_device_eval_batch_size=eval_batch_size,
        seed=seed,
        fp16=fp16,
        bf16=bf16,
        dataloader_num_workers=dataloader_num_workers,
        dataloader_pin_memory=torch.cuda.is_available(),
    )

    trainer = Trainer(
        model=model,
        args=args,
        processing_class=tokenizer,
        data_collator=DataCollatorWithPadding(tokenizer=tokenizer),
    )

    predictions = trainer.predict(tokenized_dataset)
    probabilities = softmax_np(predictions.predictions)
    pseudo_labels = np.argmax(probabilities, axis=-1)
    confidences = np.max(probabilities, axis=-1)

    relabeled = df.copy()
    relabeled["original_label"] = relabeled["label"]
    relabeled["label"] = pseudo_labels.astype(int)
    relabeled["teacher_confidence"] = confidences.astype(float)
    relabeled["teacher_changed_label"] = relabeled["label"] != relabeled["original_label"]

    before_count = len(relabeled)
    if min_confidence > 0:
        relabeled = relabeled[relabeled["teacher_confidence"] >= min_confidence].reset_index(drop=True)

    summary = {
        "dataset": dataset_name,
        "before_count": before_count,
        "after_confidence_filter_count": len(relabeled),
        "min_confidence": min_confidence,
        "original_label_counts": {
            LABEL_ID_TO_NAME[int(label)]: int(count)
            for label, count in df["label"].value_counts().sort_index().items()
        },
        "teacher_label_counts": summarize_labels(relabeled),
        "changed_label_count": int(relabeled["teacher_changed_label"].sum()) if len(relabeled) else 0,
        "changed_label_share": float(relabeled["teacher_changed_label"].mean()) if len(relabeled) else 0.0,
        "mean_confidence": float(relabeled["teacher_confidence"].mean()) if len(relabeled) else 0.0,
        "median_confidence": float(relabeled["teacher_confidence"].median()) if len(relabeled) else 0.0,
    }

    save_json(output_dir / "relabeling" / f"{dataset_name}_summary.json", summary)

    del trainer
    gc.collect()
    shutil.rmtree(trainer_tmp_dir, ignore_errors=True)

    return relabeled, summary


def summarize_labels(df: pd.DataFrame) -> dict[str, int]:
    counts = df["label"].value_counts().sort_index().to_dict()
    return {LABEL_ID_TO_NAME[label]: int(count) for label, count in counts.items()}


def save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def teacher_weights_exist(path: Path | None) -> bool:
    """True, если по пути лежит сохранённый teacher (есть config.json)."""
    return path is not None and (path / "config.json").exists()


def teacher_cache_meta(args: argparse.Namespace, real_train_part: pd.DataFrame) -> dict[str, Any]:
    """Параметры, от которых зависят веса teacher. Кладутся рядом с кэшем."""
    return {
        "model_name": args.model_name,
        "seed": args.seed,
        "val_size": args.val_size,
        "max_length": args.max_length,
        "epochs": args.epochs,
        "batch_size": args.batch_size,
        "gradient_accumulation_steps": args.gradient_accumulation_steps,
        "learning_rate": args.learning_rate,
        "weight_decay": args.weight_decay,
        "warmup_ratio": args.warmup_ratio,
        "real_train_path": str(args.real_train_path),
        "teacher_train_size": int(len(real_train_part)),
    }


def warn_on_teacher_cache_mismatch(
    path: Path,
    args: argparse.Namespace,
    real_train_part: pd.DataFrame,
) -> None:
    """Предупредить, если кэшированный teacher обучен на других настройках."""
    meta_path = path / "teacher_cache_meta.json"
    if not meta_path.exists():
        print("[WARN] У кэшированного teacher нет meta — не могу проверить совпадение настроек.")
        return

    cached = json.loads(meta_path.read_text(encoding="utf-8"))
    expected = teacher_cache_meta(args, real_train_part)
    important = ["model_name", "seed", "val_size", "real_train_path", "teacher_train_size"]
    diffs = [(key, cached.get(key), expected[key]) for key in important if cached.get(key) != expected[key]]

    if diffs:
        print("[WARN] Кэшированный teacher обучен с ДРУГИМИ настройками:")
        for key, was, now in diffs:
            print(f"  - {key}: cached={was!r} current={now!r}")
        print("  Удалите папку кэша, если это нежелательно (teacher переобучится).")


def scenario_summary_rows(scenarios: dict[str, Scenario]) -> list[dict[str, Any]]:
    rows = []

    for name, scenario in scenarios.items():
        rows.append(
            {
                "scenario": name,
                "train_size": len(scenario.train_df),
                "validation_size": len(scenario.validation_df),
                "test_size": len(scenario.test_df),
                "train_label_counts": json.dumps(
                    summarize_labels(scenario.train_df),
                    ensure_ascii=False,
                ),
            }
        )

    return rows


def train_scenario(
    scenario: Scenario,
    model_name: str,
    tokenizer,
    output_dir: Path,
    max_length: int,
    epochs: float,
    max_steps: int,
    batch_size: int,
    eval_batch_size: int,
    gradient_accumulation_steps: int,
    learning_rate: float,
    weight_decay: float,
    warmup_ratio: float,
    seed: int,
    fp16: bool,
    bf16: bool,
    gradient_checkpointing: bool,
    dataloader_num_workers: int,
) -> dict[str, Any]:
    print("=" * 80)
    print(f"Scenario: {scenario.name}")
    print(f"Train size: {len(scenario.train_df)} | Validation size: {len(scenario.validation_df)} | Test size: {len(scenario.test_df)}")
    print(f"Train labels: {summarize_labels(scenario.train_df)}")
    print("=" * 80)

    scenario_dir = output_dir / scenario.name
    reports_dir = scenario_dir / "reports"
    trainer_tmp_dir = output_dir / "_trainer_tmp" / scenario.name

    reports_dir.mkdir(parents=True, exist_ok=True)
    trainer_tmp_dir.mkdir(parents=True, exist_ok=True)

    train_dataset = tokenize_dataset(to_hf_dataset(scenario.train_df), tokenizer, max_length=max_length)
    validation_dataset = tokenize_dataset(to_hf_dataset(scenario.validation_df), tokenizer, max_length=max_length)
    test_dataset = tokenize_dataset(to_hf_dataset(scenario.test_df), tokenizer, max_length=max_length)

    model = AutoModelForSequenceClassification.from_pretrained(
        model_name,
        num_labels=len(LABEL_ID_TO_NAME),
        id2label=LABEL_ID_TO_NAME,
        label2id=LABEL_NAME_TO_ID,
    )

    if gradient_checkpointing:
        model.gradient_checkpointing_enable()
        model.config.use_cache = False

    args = TrainingArguments(
        output_dir=str(trainer_tmp_dir),
        eval_strategy="epoch",
        save_strategy="no",
        logging_strategy="epoch",
        learning_rate=learning_rate,
        per_device_train_batch_size=batch_size,
        per_device_eval_batch_size=eval_batch_size,
        gradient_accumulation_steps=gradient_accumulation_steps,
        num_train_epochs=epochs,
        max_steps=max_steps,
        weight_decay=weight_decay,
        warmup_ratio=warmup_ratio,
        load_best_model_at_end=False,
        report_to="none",
        seed=seed,
        fp16=fp16,
        bf16=bf16,
        dataloader_num_workers=dataloader_num_workers,
        dataloader_pin_memory=torch.cuda.is_available(),
    )

    trainer = Trainer(
        model=model,
        args=args,
        train_dataset=train_dataset,
        eval_dataset=validation_dataset,
        processing_class=tokenizer,
        data_collator=DataCollatorWithPadding(tokenizer=tokenizer),
        compute_metrics=build_compute_metrics(),
    )

    trainer.train()

    val_metrics = trainer.evaluate(validation_dataset, metric_key_prefix="val")
    test_metrics = trainer.evaluate(test_dataset, metric_key_prefix="test")
    predictions = trainer.predict(test_dataset)

    y_true = predictions.label_ids
    y_pred = np.argmax(predictions.predictions, axis=-1)

    report = classification_report(
        y_true,
        y_pred,
        labels=sorted(LABEL_ID_TO_NAME),
        target_names=[LABEL_ID_TO_NAME[index] for index in sorted(LABEL_ID_TO_NAME)],
        zero_division=0,
        output_dict=True,
    )

    save_json(reports_dir / "classification_report_test.json", report)

    result = {
        "scenario": scenario.name,
        "model_name": model_name,
        "train_size": len(scenario.train_df),
        "validation_size": len(scenario.validation_df),
        "test_size": len(scenario.test_df),
        "train_label_counts": json.dumps(summarize_labels(scenario.train_df), ensure_ascii=False),
        "val_accuracy": val_metrics.get("val_accuracy"),
        "val_macro_f1": val_metrics.get("val_macro_f1"),
        "val_weighted_f1": val_metrics.get("val_weighted_f1"),
        "val_macro_precision": val_metrics.get("val_macro_precision"),
        "val_macro_recall": val_metrics.get("val_macro_recall"),
        "test_accuracy": test_metrics.get("test_accuracy"),
        "test_macro_f1": test_metrics.get("test_macro_f1"),
        "test_weighted_f1": test_metrics.get("test_weighted_f1"),
        "test_macro_precision": test_metrics.get("test_macro_precision"),
        "test_macro_recall": test_metrics.get("test_macro_recall"),
    }

    save_json(reports_dir / "metrics.json", result)

    print("\nTest metrics:")
    for key in ["test_accuracy", "test_macro_f1", "test_weighted_f1", "test_macro_precision", "test_macro_recall"]:
        print(f"{key}: {result[key]:.4f}")

    del trainer
    del model
    gc.collect()

    if torch.cuda.is_available():
        torch.cuda.empty_cache()

    shutil.rmtree(trainer_tmp_dir, ignore_errors=True)

    return result


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()

    parser.add_argument("--model_name", type=str, default=DEFAULT_MODEL)
    parser.add_argument("--real_train_path", type=Path, default=Path("data/train.jsonl"))
    parser.add_argument("--real_test_path", type=Path, default=Path("data/test.jsonl"))
    parser.add_argument("--basic_path", type=Path, default=Path("data/synthetic_basic_aspect_static5_v2.json"))
    parser.add_argument(
        "--attr_path",
        type=Path,
        default=Path("data/synthetic_attr_aspect_attr_v2_openrouter.jsonl"),
    )
    parser.add_argument("--output_dir", type=Path, default=DEFAULT_OUTPUT_DIR)

    parser.add_argument(
        "--scenarios",
        nargs="+",
        default=DEFAULT_SCENARIOS,
        choices=SCENARIO_CHOICES,
    )

    parser.add_argument("--val_size", type=float, default=0.15)
    parser.add_argument("--max_length", type=int, default=128)
    parser.add_argument("--epochs", type=float, default=4.0)
    parser.add_argument("--max_steps", type=int, default=-1)
    parser.add_argument("--batch_size", type=int, default=4)
    parser.add_argument("--eval_batch_size", type=int, default=8)
    parser.add_argument("--gradient_accumulation_steps", type=int, default=4)
    parser.add_argument("--learning_rate", type=float, default=2e-5)
    parser.add_argument("--weight_decay", type=float, default=0.01)
    parser.add_argument("--warmup_ratio", type=float, default=0.06)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--synthetic_limit_per_label", type=int, default=0)
    parser.add_argument(
        "--text_only",
        action="store_true",
        help="Отключить аспект во входе модели и обучать старый text-only baseline.",
    )
    parser.add_argument(
        "--topup_extra_per_label",
        type=int,
        default=200,
        help=(
            "Сколько синтетических примеров на класс добавить сверх балансировки "
            "для сценариев *_topup."
        ),
    )
    parser.add_argument(
        "--limited_real_per_label",
        type=int,
        default=500,
        help=(
            "Сколько real train примеров на класс брать для low-resource "
            "сценариев вроде real500_attr_1to3."
        ),
    )
    parser.add_argument(
        "--synthetic_per_real",
        type=int,
        default=3,
        help=(
            "Сколько synthetic примеров брать на один real пример того же класса "
            "для сценариев вроде real500_attr_1to3."
        ),
    )
    parser.add_argument(
        "--synthetic_label_source",
        choices=["original", "teacher"],
        default="original",
        help=(
            "original: использовать метки генератора; teacher: переразметить синтетику "
            "ruRoBERT-teacher, обученным на real train split или загруженным из --teacher_model_path."
        ),
    )
    parser.add_argument(
        "--teacher_model_path",
        type=Path,
        default=None,
        help=(
            "Путь-кэш для teacher-модели. Если по пути уже есть веса (config.json) — "
            "teacher загружается оттуда и НЕ переобучается. Если пути нет — teacher "
            "обучается на real train split и СОХРАНЯЕТСЯ туда для следующих запусков. "
            "Если флаг не указан, teacher обучается в памяти без сохранения (старое поведение)."
        ),
    )
    parser.add_argument(
        "--relabel_min_confidence",
        type=float,
        default=0.0,
        help="Отбрасывать pseudo-labeled синтетику с confidence ниже этого порога.",
    )
    parser.add_argument("--dataloader_num_workers", type=int, default=2)
    parser.add_argument("--gradient_checkpointing", action="store_true")
    parser.add_argument("--no_fp16", action="store_true")
    parser.add_argument("--bf16", action="store_true")
    parser.add_argument("--stop_on_error", action="store_true")
    parser.add_argument("--overwrite_results", action="store_true")
    parser.add_argument("--dry_run", action="store_true")

    return parser.parse_args()


def main() -> None:
    args = parse_args()
    fix_seed(args.seed)

    args.output_dir.mkdir(parents=True, exist_ok=True)

    cuda_available = torch.cuda.is_available()
    if not cuda_available:
        print("[WARN] CUDA is not available. ruRoBERTa-large training on CPU will be very slow.")

    fp16 = cuda_available and not args.no_fp16 and not args.bf16
    bf16 = cuda_available and args.bf16

    print(f"Model: {args.model_name}")
    print(f"CUDA available: {cuda_available}")
    if cuda_available:
        print(f"GPU: {torch.cuda.get_device_name(0)}")
    print(f"fp16={fp16} bf16={bf16}")

    use_aspect = not args.text_only
    input_format = "text+aspect" if use_aspect else "text"
    needs_basic = any(scenario in BASIC_SCENARIOS for scenario in args.scenarios)
    needs_attr = any(scenario in ATTR_SCENARIOS for scenario in args.scenarios)
    needs_teacher = args.synthetic_label_source == "teacher" and (needs_basic or needs_attr)
    print(f"Input format: {input_format}")

    real_train = load_dataset(
        args.real_train_path,
        "real_train",
        use_aspect=use_aspect,
        require_aspect=use_aspect,
    )
    real_test = load_dataset(
        args.real_test_path,
        "real_test",
        use_aspect=use_aspect,
        require_aspect=use_aspect,
    )
    basic = (
        load_dataset(
            args.basic_path,
            "basic_v3",
            use_aspect=use_aspect,
            require_aspect=False,
        )
        if needs_basic
        else empty_dataset("basic_v3")
    )
    attr = (
        load_dataset(
            args.attr_path,
            "attr_aspect",
            use_aspect=use_aspect,
            require_aspect=use_aspect,
        )
        if needs_attr
        else empty_dataset("attr_aspect")
    )

    real_train_part, real_val = split_real_train(real_train, val_size=args.val_size, seed=args.seed)

    tokenizer = None
    if needs_teacher or not args.dry_run:
        tokenizer = AutoTokenizer.from_pretrained(args.model_name)

    relabeling_summaries = {}
    if args.synthetic_label_source == "teacher" and not (needs_basic or needs_attr):
        print("[WARN] synthetic_label_source=teacher ignored: selected scenarios do not use synthetic data.")

    if needs_teacher:
        if teacher_weights_exist(args.teacher_model_path):
            print(f"Loading cached teacher model from: {args.teacher_model_path}")
            warn_on_teacher_cache_mismatch(args.teacher_model_path, args, real_train_part)
            teacher_model = AutoModelForSequenceClassification.from_pretrained(args.teacher_model_path)
        else:
            teacher_model = train_teacher_model(
                real_train_part=real_train_part,
                real_val=real_val,
                model_name=args.model_name,
                tokenizer=tokenizer,
                output_dir=args.output_dir,
                max_length=args.max_length,
                epochs=args.epochs,
                max_steps=args.max_steps,
                batch_size=args.batch_size,
                eval_batch_size=args.eval_batch_size,
                gradient_accumulation_steps=args.gradient_accumulation_steps,
                learning_rate=args.learning_rate,
                weight_decay=args.weight_decay,
                warmup_ratio=args.warmup_ratio,
                seed=args.seed,
                fp16=fp16,
                bf16=bf16,
                gradient_checkpointing=args.gradient_checkpointing,
                dataloader_num_workers=args.dataloader_num_workers,
            )

            if args.teacher_model_path is not None:
                print(f"Saving teacher model to cache: {args.teacher_model_path}")
                args.teacher_model_path.mkdir(parents=True, exist_ok=True)
                teacher_model.save_pretrained(args.teacher_model_path)
                tokenizer.save_pretrained(args.teacher_model_path)
                save_json(
                    args.teacher_model_path / "teacher_cache_meta.json",
                    teacher_cache_meta(args, real_train_part),
                )

        if needs_basic:
            basic, relabeling_summaries["basic_v3"] = relabel_with_teacher(
                df=basic,
                dataset_name="basic_v3",
                model=teacher_model,
                tokenizer=tokenizer,
                output_dir=args.output_dir,
                max_length=args.max_length,
                eval_batch_size=args.eval_batch_size,
                seed=args.seed,
                fp16=fp16,
                bf16=bf16,
                dataloader_num_workers=args.dataloader_num_workers,
                min_confidence=args.relabel_min_confidence,
            )

        if needs_attr:
            attr, relabeling_summaries["attr_aspect"] = relabel_with_teacher(
                df=attr,
                dataset_name="attr_aspect",
                model=teacher_model,
                tokenizer=tokenizer,
                output_dir=args.output_dir,
                max_length=args.max_length,
                eval_batch_size=args.eval_batch_size,
                seed=args.seed,
                fp16=fp16,
                bf16=bf16,
                dataloader_num_workers=args.dataloader_num_workers,
                min_confidence=args.relabel_min_confidence,
            )
        save_json(args.output_dir / "relabeling" / "summary.json", relabeling_summaries)

        del teacher_model
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

    full_basic = sample_per_label(basic, args.synthetic_limit_per_label, args.seed)
    full_attr = sample_per_label(attr, args.synthetic_limit_per_label, args.seed)

    scenarios = build_scenarios(
        real_train_part=real_train_part,
        real_val=real_val,
        real_test=real_test,
        basic=basic,
        attr=attr,
        full_basic=full_basic,
        full_attr=full_attr,
        topup_extra_per_label=args.topup_extra_per_label,
        limited_real_per_label=args.limited_real_per_label,
        synthetic_per_real=args.synthetic_per_real,
        seed=args.seed,
    )

    run_config = vars(args).copy()
    run_config["output_dir"] = str(args.output_dir)
    run_config["real_train_path"] = str(args.real_train_path)
    run_config["real_test_path"] = str(args.real_test_path)
    run_config["basic_path"] = str(args.basic_path)
    run_config["attr_path"] = str(args.attr_path)
    run_config["teacher_model_path"] = str(args.teacher_model_path) if args.teacher_model_path else None
    run_config["cuda_available"] = cuda_available
    run_config["gpu"] = torch.cuda.get_device_name(0) if cuda_available else None
    run_config["fp16"] = fp16
    run_config["bf16"] = bf16
    run_config["input_format"] = input_format
    save_json(args.output_dir / "run_config.json", run_config)

    scenario_summary_df = pd.DataFrame(scenario_summary_rows(scenarios))
    selected_scenario_summary_df = scenario_summary_df[scenario_summary_df["scenario"].isin(args.scenarios)]
    selected_scenario_summary_df.to_csv(
        args.output_dir / "scenario_summary.csv",
        index=False,
        encoding="utf-8-sig",
    )

    if args.dry_run:
        print("\nScenario summary:")
        print(selected_scenario_summary_df)
        print(f"\nSaved: {args.output_dir / 'scenario_summary.csv'}")
        return

    results_csv_path = args.output_dir / "results.csv"
    results = []
    completed_scenarios = set()

    if results_csv_path.exists() and not args.overwrite_results:
        existing_results_df = pd.read_csv(results_csv_path)
        results = existing_results_df.to_dict("records")

        if "scenario" in existing_results_df.columns and "test_macro_f1" in existing_results_df.columns:
            completed_scenarios = set(
                existing_results_df.loc[
                    existing_results_df["test_macro_f1"].notna(),
                    "scenario",
                ].astype(str)
            )

        if completed_scenarios:
            print(f"Will skip completed scenarios from existing results.csv: {sorted(completed_scenarios)}")

    for scenario_name in args.scenarios:
        if scenario_name in completed_scenarios:
            print(f"Skipping completed scenario: {scenario_name}")
            continue

        try:
            result = train_scenario(
                scenario=scenarios[scenario_name],
                model_name=args.model_name,
                tokenizer=tokenizer,
                output_dir=args.output_dir,
                max_length=args.max_length,
                epochs=args.epochs,
                max_steps=args.max_steps,
                batch_size=args.batch_size,
                eval_batch_size=args.eval_batch_size,
                gradient_accumulation_steps=args.gradient_accumulation_steps,
                learning_rate=args.learning_rate,
                weight_decay=args.weight_decay,
                warmup_ratio=args.warmup_ratio,
                seed=args.seed,
                fp16=fp16,
                bf16=bf16,
                gradient_checkpointing=args.gradient_checkpointing,
                dataloader_num_workers=args.dataloader_num_workers,
            )
        except RuntimeError as error:
            print(f"\n[ERROR] Scenario {scenario_name} failed: {error}")
            if torch.cuda.is_available():
                torch.cuda.empty_cache()

            shutil.rmtree(args.output_dir / "_trainer_tmp" / scenario_name, ignore_errors=True)

            result = {
                "scenario": scenario_name,
                "model_name": args.model_name,
                "status": "failed",
                "error": str(error),
            }

            if args.stop_on_error:
                raise
        except KeyboardInterrupt:
            print(f"\n[INTERRUPTED] Scenario {scenario_name} interrupted by user.")
            if torch.cuda.is_available():
                torch.cuda.empty_cache()

            shutil.rmtree(args.output_dir / "_trainer_tmp" / scenario_name, ignore_errors=True)
            raise

        results.append(result)

        results_df = pd.DataFrame(results)
        results_df.to_csv(results_csv_path, index=False, encoding="utf-8-sig")

    results_df = pd.DataFrame(results)
    print("\nFinal results:")
    metric_columns = [
        "scenario",
        "test_accuracy",
        "test_macro_f1",
        "test_weighted_f1",
        "test_macro_precision",
        "test_macro_recall",
    ]
    available_metric_columns = [column for column in metric_columns if column in results_df.columns]
    if "test_macro_f1" in results_df.columns:
        print(results_df[available_metric_columns].sort_values("test_macro_f1", ascending=False))
    else:
        print(results_df)
    print(f"\nSaved: {results_csv_path}")


if __name__ == "__main__":
    main()
