import argparse
import json
import math
import re
from collections import Counter
from itertools import combinations
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity
from tqdm import tqdm


RANDOM_SEED = 42
np.random.seed(RANDOM_SEED)

LABEL_MAP = {
    0: "neutral",
    1: "positive",
    2: "negative",
    "0": "neutral",
    "1": "positive",
    "2": "negative",
}


def read_jsonl(path: Path) -> pd.DataFrame:
    rows = []

    with path.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            line = line.strip()
            if not line:
                continue

            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as error:
                print(f"[WARN] {path.name}:{line_number} не удалось прочитать JSON: {error}")

    df = pd.DataFrame(rows)

    if "text" not in df.columns and "context" in df.columns:
        df["text"] = df["context"].map(extract_context_text)

    if "text" not in df.columns:
        raise ValueError(f"В файле {path} нет колонки text")

    if "label" not in df.columns:
        raise ValueError(f"В файле {path} нет колонки label")

    df["text"] = df["text"].astype(str).map(normalize_spaces)
    df["label"] = df["label"].map(normalize_label)

    return df


def extract_context_text(context: Any) -> str:
    if isinstance(context, dict):
        return str(context.get("text", ""))

    return ""


def normalize_label(label: Any) -> str:
    return LABEL_MAP.get(label, str(label))


def normalize_spaces(text: str) -> str:
    return " ".join(text.strip().split())


def normalize_for_duplicate_check(text: str) -> str:
    text = text.lower()
    text = re.sub(r"https?://\S+", " URL ", text)
    text = re.sub(r"@\w+", " USER ", text)
    text = re.sub(r"#\w+", " HASHTAG ", text)
    text = re.sub(r"[^\w\sёа-яА-Я-]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def tokenize(text: str) -> list[str]:
    text = text.lower()
    return re.findall(r"[а-яёa-z0-9]+", text)


def get_ngrams(tokens: list[str], n: int) -> list[tuple[str, ...]]:
    if len(tokens) < n:
        return []
    return [tuple(tokens[i : i + n]) for i in range(len(tokens) - n + 1)]


def lexical_diversity(texts: list[str]) -> dict[str, float]:
    tokens = []
    for text in texts:
        tokens.extend(tokenize(text))

    if not tokens:
        return {
            "token_count": 0,
            "vocab_size": 0,
            "type_token_ratio": 0.0,
        }

    vocab = set(tokens)

    return {
        "token_count": len(tokens),
        "vocab_size": len(vocab),
        "type_token_ratio": len(vocab) / len(tokens),
    }


def ngram_diversity(texts: list[str], n: int) -> dict[str, float]:
    all_ngrams = []

    for text in texts:
        tokens = tokenize(text)
        all_ngrams.extend(get_ngrams(tokens, n))

    if not all_ngrams:
        return {
            f"{n}gram_count": 0,
            f"{n}gram_unique": 0,
            f"{n}gram_unique_ratio": 0.0,
            f"{n}gram_repetition_rate": 0.0,
        }

    counts = Counter(all_ngrams)
    total = len(all_ngrams)
    unique = len(counts)

    repeated_count = sum(count for count in counts.values() if count > 1)

    return {
        f"{n}gram_count": total,
        f"{n}gram_unique": unique,
        f"{n}gram_unique_ratio": unique / total,
        f"{n}gram_repetition_rate": repeated_count / total,
    }


def inter_sample_ngram_frequency(texts: list[str], n: int = 2) -> float:
    """
    Упрощённая версия inter-sample n-gram frequency.

    Идея:
    - берём n-граммы каждого текста;
    - считаем, насколько часто n-граммы одного текста встречаются в других текстах;
    - чем ниже значение, тем меньше шаблонных повторов.

    Это не единственно возможная реализация INGF, но для сравнительного анализа
    basic vs attr vs real вполне годится. Да, метрики тоже иногда приходится
    объяснять преподавателю, который проснулся с любовью к формальностям.
    """
    doc_ngrams = []

    for text in texts:
        ngrams = set(get_ngrams(tokenize(text), n))
        if ngrams:
            doc_ngrams.append(ngrams)

    if len(doc_ngrams) < 2:
        return 0.0

    total_overlap = 0
    total_pairs = 0

    for i, j in combinations(range(len(doc_ngrams)), 2):
        overlap = len(doc_ngrams[i].intersection(doc_ngrams[j]))
        total_overlap += overlap
        total_pairs += 1

    return total_overlap / total_pairs if total_pairs else 0.0


def sample_texts_for_similarity(
    texts: list[str],
    max_samples: int,
) -> list[str]:
    if len(texts) <= max_samples:
        return texts

    indices = np.random.choice(len(texts), size=max_samples, replace=False)
    return [texts[i] for i in indices]


def average_pairwise_cosine_similarity(
    texts: list[str],
    model: SentenceTransformer,
    max_samples: int = 500,
    batch_size: int = 64,
) -> float:
    """
    Средняя попарная cosine similarity.

    Важно:
    - O(n^2), поэтому для больших наборов делаем sample.
    - Чем ниже значение внутри одного класса, тем выше разнообразие.
    - Но слишком низкое значение тоже подозрительно: тексты могут быть просто
      разрозненным мусором. Спасибо, реальность, ты как всегда.
    """
    texts = sample_texts_for_similarity(texts, max_samples=max_samples)

    if len(texts) < 2:
        return 0.0

    embeddings = model.encode(
        texts,
        batch_size=batch_size,
        show_progress_bar=False,
        normalize_embeddings=True,
    )

    sim_matrix = cosine_similarity(embeddings)

    upper_indices = np.triu_indices_from(sim_matrix, k=1)
    pairwise_values = sim_matrix[upper_indices]

    return float(pairwise_values.mean())


def length_stats(texts: list[str]) -> dict[str, float]:
    lengths_words = [len(tokenize(text)) for text in texts]
    lengths_chars = [len(text) for text in texts]

    if not lengths_words:
        return {
            "words_mean": 0.0,
            "words_median": 0.0,
            "words_min": 0.0,
            "words_max": 0.0,
            "chars_mean": 0.0,
            "chars_median": 0.0,
        }

    return {
        "words_mean": float(np.mean(lengths_words)),
        "words_median": float(np.median(lengths_words)),
        "words_min": float(np.min(lengths_words)),
        "words_max": float(np.max(lengths_words)),
        "chars_mean": float(np.mean(lengths_chars)),
        "chars_median": float(np.median(lengths_chars)),
    }


def duplicate_stats(texts: list[str]) -> dict[str, float]:
    normalized = [normalize_for_duplicate_check(text) for text in texts]
    counts = Counter(normalized)

    total = len(normalized)
    unique = len(counts)
    duplicate_items = sum(count - 1 for count in counts.values() if count > 1)

    return {
        "total": total,
        "unique_texts": unique,
        "duplicate_count": duplicate_items,
        "duplicate_rate": duplicate_items / total if total else 0.0,
    }


def label_distribution(df: pd.DataFrame) -> dict[str, float]:
    counts = df["label"].value_counts().to_dict()
    total = len(df)

    result = {}

    for label, count in sorted(counts.items()):
        result[f"label_count_{label}"] = count
        result[f"label_share_{label}"] = count / total if total else 0.0

    if counts:
        max_count = max(counts.values())
        min_count = min(counts.values())
        result["class_imbalance_ratio"] = max_count / min_count if min_count else math.inf
    else:
        result["class_imbalance_ratio"] = 0.0

    return result


def evaluate_dataset_global(
    dataset_name: str,
    df: pd.DataFrame,
    embedder: SentenceTransformer,
    max_similarity_samples: int,
) -> dict[str, Any]:
    texts = df["text"].tolist()

    metrics = {
        "dataset": dataset_name,
        "level": "global",
    }

    metrics.update(duplicate_stats(texts))
    metrics.update(label_distribution(df))
    metrics.update(length_stats(texts))
    metrics.update(lexical_diversity(texts))

    for n in [1, 2, 3]:
        metrics.update(ngram_diversity(texts, n=n))

    metrics["inter_sample_2gram_frequency"] = inter_sample_ngram_frequency(texts, n=2)
    metrics["avg_pairwise_cosine_similarity"] = average_pairwise_cosine_similarity(
        texts=texts,
        model=embedder,
        max_samples=max_similarity_samples,
    )

    return metrics


def evaluate_dataset_by_class(
    dataset_name: str,
    df: pd.DataFrame,
    embedder: SentenceTransformer,
    max_similarity_samples: int,
) -> list[dict[str, Any]]:
    rows = []

    for label, group in df.groupby("label"):
        texts = group["text"].tolist()

        metrics = {
            "dataset": dataset_name,
            "level": "class",
            "label": label,
        }

        metrics.update(duplicate_stats(texts))
        metrics.update(length_stats(texts))
        metrics.update(lexical_diversity(texts))

        for n in [1, 2, 3]:
            metrics.update(ngram_diversity(texts, n=n))

        metrics["inter_sample_2gram_frequency"] = inter_sample_ngram_frequency(texts, n=2)
        metrics["avg_pairwise_cosine_similarity"] = average_pairwise_cosine_similarity(
            texts=texts,
            model=embedder,
            max_samples=max_similarity_samples,
        )

        rows.append(metrics)

    return rows


def plot_label_distribution(
    datasets: dict[str, pd.DataFrame],
    output_dir: Path,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)

    labels = sorted(
        set(
            label
            for df in datasets.values()
            for label in df["label"].unique().tolist()
        )
    )

    rows = []

    for dataset_name, df in datasets.items():
        counts = df["label"].value_counts().to_dict()

        for label in labels:
            rows.append(
                {
                    "dataset": dataset_name,
                    "label": label,
                    "count": counts.get(label, 0),
                }
            )

    plot_df = pd.DataFrame(rows)

    pivot = plot_df.pivot(index="dataset", columns="label", values="count")
    pivot.plot(kind="bar", figsize=(12, 6))

    plt.title("Распределение классов по наборам данных")
    plt.xlabel("Набор данных")
    plt.ylabel("Количество текстов")
    plt.xticks(rotation=30, ha="right")
    plt.tight_layout()
    plt.savefig(output_dir / "label_distribution.png", dpi=200)
    plt.close()


def plot_metric_bar(
    metrics_df: pd.DataFrame,
    metric_name: str,
    output_dir: Path,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)

    data = metrics_df[metrics_df["level"] == "global"].copy()
    data = data.sort_values("dataset")

    plt.figure(figsize=(12, 6))
    plt.bar(data["dataset"], data[metric_name])

    plt.title(metric_name)
    plt.xlabel("Набор данных")
    plt.ylabel(metric_name)
    plt.xticks(rotation=30, ha="right")
    plt.tight_layout()
    plt.savefig(output_dir / f"{metric_name}.png", dpi=200)
    plt.close()


def main() -> None:
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--files",
        nargs="+",
        required=True,
        help="Список jsonl-файлов для оценки",
    )
    parser.add_argument(
        "--names",
        nargs="+",
        default=None,
        help="Названия наборов. Если не указать, будут использованы имена файлов",
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default="reports",
    )
    parser.add_argument(
        "--embedding-model",
        type=str,
        default="sentence-transformers/paraphrase-multilingual-mpnet-base-v2",
        help="Модель эмбеддингов для русского текста",
    )
    parser.add_argument(
        "--max-similarity-samples",
        type=int,
        default=500,
        help="Максимум текстов на набор/класс для pairwise cosine similarity",
    )

    args = parser.parse_args()

    file_paths = [Path(path) for path in args.files]

    if args.names is not None and len(args.names) != len(file_paths):
        raise ValueError("Количество --names должно совпадать с количеством --files")

    dataset_names = args.names or [path.stem for path in file_paths]

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    print("Загружаю модель эмбеддингов...")
    embedder = SentenceTransformer(args.embedding_model)

    datasets = {}

    for dataset_name, path in zip(dataset_names, file_paths):
        print(f"Читаю {path}...")
        datasets[dataset_name] = read_jsonl(path)

    global_rows = []
    class_rows = []

    for dataset_name, df in tqdm(datasets.items(), desc="Оценка наборов"):
        global_metrics = evaluate_dataset_global(
            dataset_name=dataset_name,
            df=df,
            embedder=embedder,
            max_similarity_samples=args.max_similarity_samples,
        )
        global_rows.append(global_metrics)

        class_metrics = evaluate_dataset_by_class(
            dataset_name=dataset_name,
            df=df,
            embedder=embedder,
            max_similarity_samples=args.max_similarity_samples,
        )
        class_rows.extend(class_metrics)

    global_df = pd.DataFrame(global_rows)
    class_df = pd.DataFrame(class_rows)

    global_csv = output_dir / "dataset_metrics.csv"
    class_csv = output_dir / "class_metrics.csv"

    global_df.to_csv(global_csv, index=False, encoding="utf-8-sig")
    class_df.to_csv(class_csv, index=False, encoding="utf-8-sig")

    plots_dir = output_dir / "plots"

    plot_label_distribution(datasets, plots_dir)

    for metric in [
        "duplicate_rate",
        "type_token_ratio",
        "2gram_unique_ratio",
        "3gram_unique_ratio",
        "inter_sample_2gram_frequency",
        "avg_pairwise_cosine_similarity",
        "words_mean",
        "class_imbalance_ratio",
    ]:
        if metric in global_df.columns:
            plot_metric_bar(global_df, metric, plots_dir)

    print("\nГотово.")
    print(f"Глобальные метрики: {global_csv}")
    print(f"Метрики по классам: {class_csv}")
    print(f"Графики: {plots_dir}")


if __name__ == "__main__":
    main()
