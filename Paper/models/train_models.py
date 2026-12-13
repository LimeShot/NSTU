import os
import json
import random
import argparse
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
import torch

from datasets import Dataset, DatasetDict
from sklearn.model_selection import train_test_split
from sklearn.metrics import (
    accuracy_score,
    precision_recall_fscore_support,
    classification_report,
)

from transformers import (
    AutoTokenizer,
    AutoModelForSequenceClassification,
    TrainingArguments,
    Trainer,
    DataCollatorWithPadding,
    set_seed,
)


# =========================
# Поля текущего датасета
# =========================

SENTIMENT_LABELS = {
    0: "neutral",
    1: "positive",
    2: "negative",
}


# =========================
# Пути по умолчанию
# =========================

DEFAULT_DATA_DIR = Path("data")
DEFAULT_TRAIN_PATH = DEFAULT_DATA_DIR / "train.jsonl"
DEFAULT_TEST_PATH = DEFAULT_DATA_DIR / "test.jsonl"
DEFAULT_OUTPUT_DIR = Path("model_comparison_results")


# =========================
# Настройки моделей
# =========================

MODELS = {
    "rubert_deeppavlov": "DeepPavlov/rubert-base-cased",
    "rubert_ai_forever": "ai-forever/ruBert-base",
    "rubert_conversational": "DeepPavlov/rubert-base-cased-conversational",
    "rubert_tiny2": "cointegrated/rubert-tiny2",
    "xlm_roberta_base": "FacebookAI/xlm-roberta-base",

    # Можно включить, если есть нормальная GPU и желание страдать осознанно
    "ruroberta_large": "ai-forever/ruRoberta-large",
    "rubert_large": "ai-forever/ruBert-large",
}


# =========================
# Воспроизводимость
# =========================

def fix_seed(seed: int = 42):
    set_seed(seed)
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)

    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


# =========================
# Загрузка JSONL
# =========================

def load_jsonl(path: str) -> pd.DataFrame:
    rows = []

    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue

            item = json.loads(line)

            context = item.get("context") or {}
            aspect_data = item.get("aspect") or {}

            text = context.get("text", "")
            aspect = get_aspect_text(text, aspect_data)
            aspect_ner = aspect_data.get("ner", "")
            source = item.get("source", "")
            lemmas = extract_lemmas(context.get("sentences"))
            label = item.get("label")

            if text is None or label is None:
                continue

            rows.append(
                {
                    "text": str(text),
                    "aspect": str(aspect),
                    "aspect_ner": str(aspect_ner),
                    "source": str(source),
                    "lemmas": lemmas,
                    "label": int(label),
                }
            )

    df = pd.DataFrame(rows)

    if df.empty:
        raise ValueError(f"Файл {path} пустой или не содержит нужных полей.")

    return df


def get_aspect_text(text: str, aspect_data: dict) -> str:
    aspect_text = aspect_data.get("text")
    if aspect_text:
        return str(aspect_text)

    spans = []
    for loc in aspect_data.get("aspect_loc") or []:
        try:
            start = int(loc["pos_start"])
            end = int(loc["pos_end"])
        except (KeyError, TypeError, ValueError):
            continue

        if 0 <= start < end <= len(text):
            spans.append(text[start:end])

    return " ".join(spans)


def extract_lemmas(sentences) -> str:
    if not isinstance(sentences, list):
        return ""

    lemmas = []
    for sentence in sentences:
        if not isinstance(sentence, list):
            continue

        for token in sentence:
            if not isinstance(token, dict):
                continue

            lemma = token.get("lemma")
            if lemma:
                lemmas.append(str(lemma))

    return " ".join(lemmas)


def make_input_text(
    row,
    use_aspect: bool = False,
    use_ner: bool = False,
    use_source: bool = False,
    use_lemmas: bool = False,
) -> str:
    """По умолчанию на вход модели передается только исходный текст."""
    parts = [f"Текст: {row['text']}"]

    if use_aspect and row["aspect"]:
        parts.append(f"Аспект: {row['aspect']}")

    if use_ner and row["aspect_ner"]:
        parts.append(f"Тип аспекта: {row['aspect_ner']}")

    if use_source and row["source"]:
        parts.append(f"Источник: {row['source']}")

    if use_lemmas and row["lemmas"]:
        parts.append(f"Леммы: {row['lemmas']}")

    if len(parts) == 1:
        return row["text"]

    return "\n".join(parts)


def prepare_data(
    train_path: str,
    test_path: str | None = None,
    val_size: float = 0.15,
    seed: int = 42,
    use_aspect: bool = False,
    use_ner: bool = False,
    use_source: bool = False,
    use_lemmas: bool = False,
) -> tuple[DatasetDict, list[int]]:
    train_df = load_jsonl(train_path)
    train_df["input_text"] = train_df.apply(
        lambda row: make_input_text(
            row,
            use_aspect=use_aspect,
            use_ner=use_ner,
            use_source=use_source,
            use_lemmas=use_lemmas,
        ),
        axis=1,
    )

    if test_path:
        test_df = load_jsonl(test_path)
        test_df["input_text"] = test_df.apply(
            lambda row: make_input_text(
                row,
                use_aspect=use_aspect,
                use_ner=use_ner,
                use_source=use_source,
                use_lemmas=use_lemmas,
            ),
            axis=1,
        )

        train_part, val_part = train_test_split(
            train_df,
            test_size=val_size,
            random_state=seed,
            stratify=train_df["label"],
        )
    else:
        train_part, temp_part = train_test_split(
            train_df,
            test_size=0.30,
            random_state=seed,
            stratify=train_df["label"],
        )

        val_part, test_df = train_test_split(
            temp_part,
            test_size=0.50,
            random_state=seed,
            stratify=temp_part["label"],
        )

    labels = sorted(train_df["label"].unique().tolist())

    dataset = DatasetDict(
        {
            "train": Dataset.from_pandas(train_part[["input_text", "label"]], preserve_index=False),
            "validation": Dataset.from_pandas(val_part[["input_text", "label"]], preserve_index=False),
            "test": Dataset.from_pandas(test_df[["input_text", "label"]], preserve_index=False),
        }
    )

    return dataset, labels


# =========================
# Метрики
# =========================

def build_compute_metrics(label_ids: list[int]):
    def compute_metrics(eval_pred):
        logits, labels = eval_pred
        preds = np.argmax(logits, axis=-1)

        precision_macro, recall_macro, f1_macro, _ = precision_recall_fscore_support(
            labels,
            preds,
            average="macro",
            zero_division=0,
        )

        precision_weighted, recall_weighted, f1_weighted, _ = precision_recall_fscore_support(
            labels,
            preds,
            average="weighted",
            zero_division=0,
        )

        acc = accuracy_score(labels, preds)

        return {
            "accuracy": acc,
            "macro_precision": precision_macro,
            "macro_recall": recall_macro,
            "macro_f1": f1_macro,
            "weighted_precision": precision_weighted,
            "weighted_recall": recall_weighted,
            "weighted_f1": f1_weighted,
        }

    return compute_metrics


def compute_balanced_class_weights(labels: list[int], num_labels: int) -> torch.Tensor:
    counts = np.bincount(labels, minlength=num_labels)
    total = counts.sum()

    if total == 0 or np.any(counts == 0):
        raise ValueError(f"Не получилось посчитать веса классов: counts={counts.tolist()}")

    weights = total / (num_labels * counts)
    return torch.tensor(weights, dtype=torch.float)


class WeightedLossTrainer(Trainer):
    def __init__(self, *args, class_weights: torch.Tensor | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        self.class_weights = class_weights

    def compute_loss(
        self,
        model,
        inputs,
        return_outputs=False,
        num_items_in_batch=None,
    ):
        labels = inputs.pop("labels")
        outputs = model(**inputs)
        logits = outputs.logits

        loss_fct = torch.nn.CrossEntropyLoss(
            weight=self.class_weights.to(logits.device) if self.class_weights is not None else None
        )
        loss = loss_fct(logits.view(-1, model.config.num_labels), labels.view(-1))

        return (loss, outputs) if return_outputs else loss


# =========================
# Токенизация
# =========================

def tokenize_dataset(dataset: DatasetDict, tokenizer, max_length: int):
    def tokenize_batch(batch):
        return tokenizer(
            batch["input_text"],
            truncation=True,
            max_length=max_length,
        )

    return dataset.map(tokenize_batch, batched=True)


# =========================
# Обучение одной модели
# =========================

def train_one_model(
    model_key: str,
    model_name: str,
    dataset: DatasetDict,
    label_ids: list[int],
    output_dir: str,
    max_length: int = 128,
    epochs: int = 4,
    max_steps: int = -1,
    batch_size: int = 16,
    learning_rate: float = 2e-5,
    weight_decay: float = 0.01,
    seed: int = 42,
    save_initial_model: bool = False,
    save_trained_model: bool = False,
    loss_weighting: str = "none",
):
    print("=" * 80)
    print(f"Модель: {model_key} -> {model_name}")
    print("=" * 80)

    num_labels = len(label_ids)

    id2label = {
        i: SENTIMENT_LABELS.get(label, str(label))
        for i, label in enumerate(label_ids)
    }
    label2id = {
        SENTIMENT_LABELS.get(label, str(label)): i
        for i, label in enumerate(label_ids)
    }

    # Если метки уже 0..N-1, ничего страшного.
    # Если вдруг метки будут, например, {-1, 0, 1}, переводим их в 0..N-1.
    label_to_index = {label: idx for idx, label in enumerate(label_ids)}

    def remap_labels(example):
        example["label"] = label_to_index[int(example["label"])]
        return example

    remapped_dataset = dataset.map(remap_labels)
    class_weights = None

    if loss_weighting == "balanced":
        class_weights = compute_balanced_class_weights(
            labels=remapped_dataset["train"]["label"],
            num_labels=num_labels,
        )
        print(f"Веса классов для loss: {class_weights.tolist()}")

    tokenizer = AutoTokenizer.from_pretrained(model_name)

    tokenized_dataset = tokenize_dataset(
        remapped_dataset,
        tokenizer=tokenizer,
        max_length=max_length,
    )

    data_collator = DataCollatorWithPadding(tokenizer=tokenizer)

    model = AutoModelForSequenceClassification.from_pretrained(
        model_name,
        num_labels=num_labels,
        id2label=id2label,
        label2id=label2id,
    )

    initial_model_dir = os.path.join(output_dir, "initial_models", model_key)
    trained_model_dir = os.path.join(output_dir, "trained_models", model_key)
    checkpoints_dir = os.path.join(output_dir, "checkpoints", model_key)
    reports_dir = os.path.join(output_dir, "reports", model_key)

    if save_initial_model:
        Path(initial_model_dir).mkdir(parents=True, exist_ok=True)
        model.save_pretrained(initial_model_dir)
        tokenizer.save_pretrained(initial_model_dir)

    args = TrainingArguments(
        output_dir=checkpoints_dir,

        eval_strategy="epoch",
        save_strategy="epoch" if save_trained_model else "no",
        logging_strategy="epoch",

        learning_rate=learning_rate,
        per_device_train_batch_size=batch_size,
        per_device_eval_batch_size=batch_size,
        num_train_epochs=epochs,
        max_steps=max_steps,
        weight_decay=weight_decay,

        load_best_model_at_end=save_trained_model,
        metric_for_best_model="macro_f1",
        greater_is_better=True,

        save_total_limit=1,
        report_to="none",

        seed=seed,
        fp16=torch.cuda.is_available(),
    )

    trainer_kwargs = {
        "model": model,
        "args": args,
        "train_dataset": tokenized_dataset["train"],
        "eval_dataset": tokenized_dataset["validation"],
        "processing_class": tokenizer,
        "data_collator": data_collator,
        "compute_metrics": build_compute_metrics(label_ids),
    }

    if class_weights is not None:
        trainer = WeightedLossTrainer(**trainer_kwargs, class_weights=class_weights)
    else:
        trainer = Trainer(**trainer_kwargs)

    trainer.train()

    val_metrics = trainer.evaluate(tokenized_dataset["validation"])
    test_metrics = trainer.evaluate(tokenized_dataset["test"])

    predictions = trainer.predict(tokenized_dataset["test"])
    y_pred = np.argmax(predictions.predictions, axis=-1)
    y_true = predictions.label_ids

    report = classification_report(
        y_true,
        y_pred,
        labels=list(range(num_labels)),
        target_names=[id2label[i] for i in range(num_labels)],
        zero_division=0,
        output_dict=True,
    )

    Path(reports_dir).mkdir(parents=True, exist_ok=True)

    report_path = os.path.join(reports_dir, "classification_report_test.json")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    if save_trained_model:
        Path(trained_model_dir).mkdir(parents=True, exist_ok=True)
        trainer.save_model(trained_model_dir)
        tokenizer.save_pretrained(trained_model_dir)
    else:
        shutil.rmtree(checkpoints_dir, ignore_errors=True)

    result = {
        "model_key": model_key,
        "model_name": model_name,
        "loss_weighting": loss_weighting,
        "trained_model_dir": trained_model_dir if save_trained_model else None,
        "report_path": report_path,
        "initial_model_dir": initial_model_dir if save_initial_model else None,

        "val_accuracy": val_metrics.get("eval_accuracy"),
        "val_macro_f1": val_metrics.get("eval_macro_f1"),
        "val_weighted_f1": val_metrics.get("eval_weighted_f1"),
        "val_macro_precision": val_metrics.get("eval_macro_precision"),
        "val_macro_recall": val_metrics.get("eval_macro_recall"),

        "test_accuracy": test_metrics.get("eval_accuracy"),
        "test_macro_f1": test_metrics.get("eval_macro_f1"),
        "test_weighted_f1": test_metrics.get("eval_weighted_f1"),
        "test_macro_precision": test_metrics.get("eval_macro_precision"),
        "test_macro_recall": test_metrics.get("eval_macro_recall"),
    }

    print("\nРезультаты на test:")
    for key, value in result.items():
        if key.startswith("test_"):
            print(f"{key}: {value:.4f}")

    return result


# =========================
# Основной запуск
# =========================

def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--train_path", type=str, default=str(DEFAULT_TRAIN_PATH))
    parser.add_argument("--test_path", type=str, default=str(DEFAULT_TEST_PATH))
    parser.add_argument("--output_dir", type=str, default=str(DEFAULT_OUTPUT_DIR))

    parser.add_argument("--max_length", type=int, default=128)
    parser.add_argument("--epochs", type=int, default=4)
    parser.add_argument("--max_steps", type=int, default=-1)
    parser.add_argument("--batch_size", type=int, default=16)
    parser.add_argument("--learning_rate", type=float, default=2e-5)
    parser.add_argument("--weight_decay", type=float, default=0.01)
    parser.add_argument("--val_size", type=float, default=0.15)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--loss_weighting",
        choices=["none", "balanced"],
        default="none",
        help="Как взвешивать loss. balanced помогает редким классам и часто поднимает macro F1.",
    )

    parser.add_argument(
        "--use_aspect",
        action="store_true",
        help="Добавлять aspect.text к входу модели.",
    )
    parser.add_argument(
        "--use_ner",
        action="store_true",
        help="Добавлять aspect.ner к входу модели.",
    )
    parser.add_argument(
        "--use_source",
        action="store_true",
        help="Добавлять source к входу модели.",
    )
    parser.add_argument(
        "--use_lemmas",
        action="store_true",
        help="Добавлять лемматизированный текст из context.sentences к входу модели.",
    )
    parser.add_argument(
        "--save_initial_model",
        action="store_true",
        help="Сохранить модель сразу после загрузки from_pretrained в output_dir/initial_models.",
    )
    parser.add_argument(
        "--save_trained_model",
        action="store_true",
        help="Сохранить fine-tuned веса в output_dir/trained_models. По умолчанию сохраняются только метрики.",
    )

    parser.add_argument(
        "--models",
        nargs="+",
        default=list(MODELS.keys()),
        help=f"Список моделей из: {list(MODELS.keys())}",
    )

    args = parser.parse_args()

    fix_seed(args.seed)

    Path(args.output_dir).mkdir(parents=True, exist_ok=True)

    dataset, label_ids = prepare_data(
        train_path=args.train_path,
        test_path=args.test_path,
        val_size=args.val_size,
        seed=args.seed,
        use_aspect=args.use_aspect,
        use_ner=args.use_ner,
        use_source=args.use_source,
        use_lemmas=args.use_lemmas,
    )

    print("Размеры выборок:")
    print(dataset)

    print("Метки:")
    print(label_ids)

    results = []

    for model_key in args.models:
        if model_key not in MODELS:
            raise ValueError(f"Неизвестная модель: {model_key}. Доступно: {list(MODELS.keys())}")

        model_name = MODELS[model_key]

        try:
            result = train_one_model(
                model_key=model_key,
                model_name=model_name,
                dataset=dataset,
                label_ids=label_ids,
                output_dir=args.output_dir,
                max_length=args.max_length,
                epochs=args.epochs,
                max_steps=args.max_steps,
                batch_size=args.batch_size,
                learning_rate=args.learning_rate,
                weight_decay=args.weight_decay,
                seed=args.seed,
                save_initial_model=args.save_initial_model,
                save_trained_model=args.save_trained_model,
                loss_weighting=args.loss_weighting,
            )
            results.append(result)

        except RuntimeError as e:
            print(f"\nМодель {model_key} упала. Прелесть экспериментов, ничего не скажешь.")
            print(str(e))

            if "CUDA out of memory" in str(e):
                print("Похоже, не хватило VRAM. Уменьши batch_size или max_length.")

            if torch.cuda.is_available():
                torch.cuda.empty_cache()

    results_df = pd.DataFrame(results)

    results_csv_path = os.path.join(args.output_dir, "comparison_results.csv")
    results_df.to_csv(results_csv_path, index=False, encoding="utf-8")

    print("\nИтоговая таблица:")
    print(
        results_df[
            [
                "model_key",
                "test_accuracy",
                "test_macro_f1",
                "test_weighted_f1",
                "test_macro_precision",
                "test_macro_recall",
            ]
        ].sort_values("test_macro_f1", ascending=False)
    )

    print(f"\nСохранено в: {results_csv_path}")


if __name__ == "__main__":
    main()
