#!/usr/bin/env python
"""Внутренние метрики наборов (табл. 1-2) с бутстрап-отклонениями и тестами.

Для таблиц 3-5 (качество на реальном тесте) разброс берётся по нескольким seed
(см. models/run_repeated_experiments.py). Но таблицы 1-2 — это характеристики
самого корпуса (длина, TTR, доля уникальных n-грамм, косинусная близость),
а не обучения, поэтому seed-повторность к ним неприменима. Корректный способ
дать «отклонение» здесь — бутстрап по объектам набора.

Скрипт считает по каждому набору:
  * точечную оценку метрики;
  * бутстрап-стандартное отклонение и 95% перцентильный доверительный интервал;
а также (опционально) попарные сравнения наборов:
  * длина сообщения — критерий Уэлча по длинам объектов (это среднее по объектам);
  * TTR / n-граммы / косинус — бутстрап-тест разности (корпусные величины).

Метрики совпадают по определению с synthetic_data/evaluate_datasets.py.

Пример:
  PY=... ; $PY synthetic_data/bootstrap_intrinsic_metrics.py \
    --files data/synthetic_basic_openrouter_v3.json \
            data/synthetic_aspect_attr_v3_batch_5.json \
            data/train_no_test_overlap.jsonl \
    --names "Базовый синтетический" "Атрибутивный синтетический" "Реальный обучающий" \
    --output-dir reports/intrinsic_bootstrap \
    --bootstrap 1000
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

RANDOM_SEED = 42

# Метрики, для которых считаем бутстрап. words_mean — среднее по объектам,
# остальные — корпусные величины.
METRIC_LABELS = {
    "words_mean": "Средняя длина (слов)",
    "type_token_ratio": "TTR",
    "ngram2_unique_ratio": "Доля уникальных 2-грамм",
    "ngram3_unique_ratio": "Доля уникальных 3-грамм",
    "avg_pairwise_cosine": "Средняя попарная косинусная близость",
}


# ---- чтение и токенизация (определения как в evaluate_datasets.py) ----


def normalize_spaces(text: str) -> str:
    return " ".join(str(text).strip().split())


def extract_text(item: dict[str, Any]) -> str:
    text = item.get("text")
    if text is None:
        context = item.get("context")
        if isinstance(context, dict):
            text = context.get("text", "")
    return normalize_spaces(text if text is not None else "")


def read_texts(path: Path) -> list[str]:
    """Читает тексты из jsonl или json-массива (терпимо к обоим форматам)."""
    raw = path.read_text(encoding="utf-8")
    items: list[Any] = []

    stripped = raw.lstrip()
    if stripped.startswith("["):
        items = json.loads(raw)
    else:
        for line_number, line in enumerate(raw.splitlines(), start=1):
            line = line.strip()
            if not line:
                continue
            try:
                items.append(json.loads(line))
            except json.JSONDecodeError as error:
                print(f"[WARN] {path.name}:{line_number} пропущена строка: {error}")

    texts = [extract_text(item) for item in items if isinstance(item, dict)]
    texts = [t for t in texts if t]
    if not texts:
        raise ValueError(f"В {path} не найдено текстов")
    return texts


def tokenize(text: str) -> list[str]:
    return re.findall(r"[а-яёa-z0-9]+", text.lower())


# ---- метрики на наборе индексов (бутстрап-выборке) ----


def lexical_metrics_from_tokens(token_lists: list[list[str]]) -> dict[str, float]:
    """TTR и доли уникальных 2/3-грамм по списку токенизированных текстов."""
    tokens: list[str] = []
    bigrams: list[tuple[str, ...]] = []
    trigrams: list[tuple[str, ...]] = []

    for toks in token_lists:
        tokens.extend(toks)
        bigrams.extend(tuple(toks[i : i + 2]) for i in range(len(toks) - 1))
        trigrams.extend(tuple(toks[i : i + 3]) for i in range(len(toks) - 2))

    ttr = len(set(tokens)) / len(tokens) if tokens else 0.0
    r2 = len(set(bigrams)) / len(bigrams) if bigrams else 0.0
    r3 = len(set(trigrams)) / len(trigrams) if trigrams else 0.0
    return {"type_token_ratio": ttr, "ngram2_unique_ratio": r2, "ngram3_unique_ratio": r3}


def cosine_upper_mean(sim_matrix: np.ndarray, indices: np.ndarray) -> float:
    sub = sim_matrix[np.ix_(indices, indices)]
    iu = np.triu_indices(sub.shape[0], k=1)
    return float(sub[iu].mean()) if iu[0].size else 0.0


# ---- бутстрап ----


class DatasetStats:
    """Хранит предвычисленные данные набора и его бутстрап-оценки метрик."""

    def __init__(
        self,
        name: str,
        texts: list[str],
        n_bootstrap: int,
        rng: np.random.Generator,
        sim_matrix: np.ndarray | None,
        sim_indices: np.ndarray | None,
    ) -> None:
        self.name = name
        self.n_texts = len(texts)
        self.token_lists = [tokenize(t) for t in texts]
        self.lengths = np.array([len(toks) for toks in self.token_lists], dtype=float)
        self.sim_matrix = sim_matrix  # (S, S) по подвыборке текстов
        self.sim_indices = sim_indices  # индексы исходных текстов, попавших в выборку

        # Точечные оценки на полном наборе.
        self.point: dict[str, float] = {"words_mean": float(self.lengths.mean())}
        self.point.update(lexical_metrics_from_tokens(self.token_lists))
        if sim_matrix is not None:
            full = np.arange(sim_matrix.shape[0])
            self.point["avg_pairwise_cosine"] = cosine_upper_mean(sim_matrix, full)

        # Бутстрап-распределения метрик.
        self.boot: dict[str, np.ndarray] = {key: np.empty(n_bootstrap) for key in self.point}
        n = self.n_texts
        s = sim_matrix.shape[0] if sim_matrix is not None else 0
        for b in range(n_bootstrap):
            idx = rng.integers(0, n, size=n)
            self.boot["words_mean"][b] = self.lengths[idx].mean()
            lex = lexical_metrics_from_tokens([self.token_lists[i] for i in idx])
            for key, value in lex.items():
                self.boot[key][b] = value
            if sim_matrix is not None:
                sidx = rng.integers(0, s, size=s)
                self.boot["avg_pairwise_cosine"][b] = cosine_upper_mean(sim_matrix, sidx)


def summarize(stats: DatasetStats) -> list[dict[str, Any]]:
    rows = []
    for metric, point in stats.point.items():
        boot = stats.boot[metric]
        rows.append(
            {
                "dataset": stats.name,
                "metric": metric,
                "metric_label": METRIC_LABELS.get(metric, metric),
                "n_texts": stats.n_texts,
                "estimate": point,
                "boot_std": float(boot.std(ddof=1)),
                "ci_low": float(np.percentile(boot, 2.5)),
                "ci_high": float(np.percentile(boot, 97.5)),
            }
        )
    return rows


def welch_length_test(a: DatasetStats, b: DatasetStats) -> tuple[float, float]:
    from scipy import stats as sps

    result = sps.ttest_ind(a.lengths, b.lengths, equal_var=False)
    return float(result.statistic), float(result.pvalue)


def bootstrap_diff_test(boot_a: np.ndarray, boot_b: np.ndarray) -> dict[str, float]:
    """Двусторонний бутстрап-тест разности (a - b) корпусной метрики."""
    n = min(len(boot_a), len(boot_b))
    diff = boot_a[:n] - boot_b[:n]
    p_greater = float(np.mean(diff <= 0))
    p_less = float(np.mean(diff >= 0))
    p_value = min(1.0, 2.0 * min(p_greater, p_less))
    return {
        "diff": float(diff.mean()),
        "ci_low": float(np.percentile(diff, 2.5)),
        "ci_high": float(np.percentile(diff, 97.5)),
        "p_value": p_value,
    }


def pairwise(stats_list: list[DatasetStats]) -> pd.DataFrame:
    rows = []
    for i in range(len(stats_list)):
        for j in range(i + 1, len(stats_list)):
            a, b = stats_list[i], stats_list[j]
            for metric in a.point:
                if metric not in b.point:
                    continue
                if metric == "words_mean":
                    t_stat, p_value = welch_length_test(a, b)
                    rows.append(
                        {
                            "metric": metric,
                            "metric_label": METRIC_LABELS.get(metric, metric),
                            "dataset_a": a.name,
                            "dataset_b": b.name,
                            "estimate_a": a.point[metric],
                            "estimate_b": b.point[metric],
                            "diff": a.point[metric] - b.point[metric],
                            "test": "welch_t",
                            "stat": t_stat,
                            "p_value": p_value,
                        }
                    )
                else:
                    res = bootstrap_diff_test(a.boot[metric], b.boot[metric])
                    rows.append(
                        {
                            "metric": metric,
                            "metric_label": METRIC_LABELS.get(metric, metric),
                            "dataset_a": a.name,
                            "dataset_b": b.name,
                            "estimate_a": a.point[metric],
                            "estimate_b": b.point[metric],
                            "diff": res["diff"],
                            "test": "bootstrap_diff",
                            "stat": float("nan"),
                            "p_value": res["p_value"],
                            "ci_low": res["ci_low"],
                            "ci_high": res["ci_high"],
                        }
                    )
    return pd.DataFrame(rows)


def build_sim_matrix(
    texts: list[str],
    model_name: str,
    max_samples: int,
    rng: np.random.Generator,
) -> tuple[np.ndarray, np.ndarray]:
    """Подвыборка текстов, эмбеддинги и матрица косинусных близостей."""
    from sentence_transformers import SentenceTransformer

    if len(texts) > max_samples:
        indices = rng.choice(len(texts), size=max_samples, replace=False)
    else:
        indices = np.arange(len(texts))

    sample = [texts[i] for i in indices]
    model = SentenceTransformer(model_name)
    embeddings = model.encode(sample, batch_size=64, show_progress_bar=False, normalize_embeddings=True)
    sim_matrix = embeddings @ embeddings.T
    return sim_matrix.astype(np.float64), indices


def fmt(value: float, digits: int, comma: bool) -> str:
    text = f"{value:.{digits}f}"
    return text.replace(".", ",") if comma else text


def write_markdown(out_dir: Path, summary: pd.DataFrame, pair_df: pd.DataFrame, comma: bool) -> None:
    lines = ["# Внутренние характеристики наборов: оценки ± бутстрап", ""]
    lines.append("Оценка ± SD (бутстрап), в скобках 95% ДИ. Для средней длины "
                 "сравнение наборов — критерий Уэлча; для корпусных метрик — "
                 "бутстрап-тест разности.")
    lines.append("")

    datasets = list(dict.fromkeys(summary["dataset"]))
    metrics = list(dict.fromkeys(summary["metric"]))
    lines.append("| Набор | " + " | ".join(METRIC_LABELS.get(m, m) for m in metrics) + " |")
    lines.append("| --- " + "| ---: " * len(metrics) + "|")
    for name in datasets:
        cells = [name]
        for metric in metrics:
            row = summary[(summary["dataset"] == name) & (summary["metric"] == metric)]
            if row.empty:
                cells.append("—")
                continue
            r = row.iloc[0]
            digits = 2 if metric == "words_mean" else 3
            cells.append(
                f"{fmt(r['estimate'], digits, comma)} ± {fmt(r['boot_std'], digits, comma)}"
            )
        lines.append("| " + " | ".join(cells) + " |")
    lines.append("")

    if not pair_df.empty:
        lines.append("## Попарные сравнения")
        lines.append("")
        lines.append("| Метрика | Набор A | Набор B | Δ (A−B) | тест | p |")
        lines.append("| --- | --- | --- | ---: | --- | ---: |")
        for _, r in pair_df.iterrows():
            digits = 2 if r["metric"] == "words_mean" else 3
            lines.append(
                f"| {r['metric_label']} | {r['dataset_a']} | {r['dataset_b']} | "
                f"{fmt(r['diff'], digits, comma)} | {r['test']} | {fmt(r['p_value'], 4, comma)} |"
            )
        lines.append("")

    (out_dir / "intrinsic_bootstrap.md").write_text("\n".join(lines), encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--files", nargs="+", required=True, help="jsonl/json файлы наборов")
    parser.add_argument("--names", nargs="+", default=None, help="Подписи наборов")
    parser.add_argument("--output-dir", type=Path, default=Path("reports/intrinsic_bootstrap"))
    parser.add_argument("--bootstrap", type=int, default=1000, help="Число бутстрап-выборок")
    parser.add_argument("--seed", type=int, default=RANDOM_SEED)
    parser.add_argument(
        "--embedding-model",
        default="sentence-transformers/paraphrase-multilingual-mpnet-base-v2",
        help="Модель эмбеддингов (как в evaluate_datasets.py)",
    )
    parser.add_argument("--max-similarity-samples", type=int, default=500)
    parser.add_argument("--skip-cosine", action="store_true", help="Не считать косинусную близость (без эмбеддингов)")
    parser.add_argument("--dot-decimal", action="store_true", help="Точка вместо запятой в .md")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    files = [Path(p) for p in args.files]
    names = args.names or [p.stem for p in files]
    if len(names) != len(files):
        raise ValueError("--names должно совпадать по числу с --files")

    args.output_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(args.seed)

    stats_list: list[DatasetStats] = []
    for name, path in zip(names, files):
        print(f"Читаю {path} ({name})...")
        texts = read_texts(path)

        sim_matrix = sim_indices = None
        if not args.skip_cosine:
            print(f"  эмбеддинги для косинуса (до {args.max_similarity_samples} текстов)...")
            sim_matrix, sim_indices = build_sim_matrix(
                texts, args.embedding_model, args.max_similarity_samples, rng
            )

        print(f"  бутстрап x{args.bootstrap}...")
        stats_list.append(
            DatasetStats(name, texts, args.bootstrap, rng, sim_matrix, sim_indices)
        )

    summary = pd.DataFrame([row for s in stats_list for row in summarize(s)])
    summary.to_csv(args.output_dir / "summary.csv", index=False, encoding="utf-8-sig")

    pair_df = pairwise(stats_list)
    pair_df.to_csv(args.output_dir / "pairwise.csv", index=False, encoding="utf-8-sig")

    write_markdown(args.output_dir, summary, pair_df, comma=not args.dot_decimal)

    print("\nОценки (estimate ± boot_std):")
    for s in stats_list:
        parts = [f"{METRIC_LABELS.get(m, m)}={s.point[m]:.3f}±{s.boot[m].std(ddof=1):.3f}" for m in s.point]
        print(f"  {s.name}: " + "; ".join(parts))
    print(f"\nСохранено в: {args.output_dir}")


if __name__ == "__main__":
    main()
