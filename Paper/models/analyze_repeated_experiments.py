#!/usr/bin/env python
"""Анализ повторных прогонов: среднее ± отклонение и стат. тесты.

Читает результаты, сгенерированные run_repeated_experiments.py
(<in_root>/<job>/seed_*/results.csv + run_config.json), группирует их по
конфигурациям таблиц 3-5 статьи и считает:

  * среднее, выборочное стандартное отклонение (ddof=1) и n по seed;
  * однофакторный дисперсионный анализ (ANOVA) внутри каждой таблицы;
  * попарный t-тест для зависимых выборок (paired, по совпадающим seed)
    каждой конфигурации против её базовой строки, с поправкой Холма;
  * размер эффекта (Cohen's d для парных разностей).

Результаты:
  <out_dir>/long_results.csv        — все (конфигурация, seed, метрики);
  <out_dir>/summary_by_config.csv   — среднее ± отклонение по конфигурациям;
  <out_dir>/anova.csv               — ANOVA по таблицам;
  <out_dir>/pairwise_tests.csv      — попарные t-тесты против baseline;
  <out_dir>/paper_tables.md         — готовые таблицы со средним ± откл. и p.

Зачем: научный руководитель просит приводить отклонения и проверять
значимость различий (t-test / ANOVA), а не сравнивать только средние.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

# Метрики, по которым считаем статистику. Первая — основная (как в статье).
METRICS = ["test_macro_f1", "test_weighted_f1", "test_accuracy"]
PRIMARY_METRIC = "test_macro_f1"

# Описание таблиц статьи. key = (scenario, label_source, conf, synthetic_per_real).
# conf — порог уверенности учителя (None для исходных меток);
# synthetic_per_real — отношение для low-resource (None вне табл.5).
TABLE_SPECS: list[dict[str, Any]] = [
    {
        "id": "synthetic_only",
        "caption": "Обучение только на синтетике (табл. 3)",
        "rows": [
            {"key": ("basic_synth", "original", None, None), "label": "Базовый, исходные", "subgroup": "basic", "baseline": True},
            {"key": ("basic_synth", "teacher", 0.7, None), "label": "Базовый, учитель 0,7", "subgroup": "basic", "baseline": False},
            {"key": ("attr_synth", "original", None, None), "label": "Атрибутивный, исходные", "subgroup": "attr", "baseline": True},
            {"key": ("attr_synth", "teacher", 0.0, None), "label": "Атрибутивный, учитель 0,0", "subgroup": "attr", "baseline": False},
            {"key": ("attr_synth", "teacher", 0.5, None), "label": "Атрибутивный, учитель 0,5", "subgroup": "attr", "baseline": False},
            {"key": ("attr_synth", "teacher", 0.7, None), "label": "Атрибутивный, учитель 0,7", "subgroup": "attr", "baseline": False},
        ],
    },
    {
        "id": "full",
        "caption": "Добавление синтетики к полной реальной выборке (табл. 4)",
        "rows": [
            {"key": ("real", "original", None, None), "label": "Только реальные", "subgroup": "full", "baseline": True},
            {"key": ("real_basic", "teacher", 0.7, None), "label": "+ базовая (учитель 0,7)", "subgroup": "full", "baseline": False},
            {"key": ("real_attr", "teacher", 0.7, None), "label": "+ атрибутивная (учитель 0,7)", "subgroup": "full", "baseline": False},
            {"key": ("real_attr_balanced", "teacher", 0.7, None), "label": "+ атрибутивная, баланс классов", "subgroup": "full", "baseline": False},
        ],
    },
    {
        "id": "lowres",
        "caption": "Добавление синтетики при ограниченных данных (табл. 5)",
        "rows": [
            {"key": ("real500", "teacher", 0.7, None), "label": "500 реальных / класс", "subgroup": "lr", "baseline": True},
            {"key": ("real500_attr_1to3", "teacher", 0.7, 1), "label": "+ атрибутивная 1:1", "subgroup": "lr", "baseline": False},
            {"key": ("real500_attr_1to3", "teacher", 0.7, 2), "label": "+ атрибутивная 1:2", "subgroup": "lr", "baseline": False},
            {"key": ("real500_attr_1to3", "teacher", 0.7, 3), "label": "+ атрибутивная 1:3", "subgroup": "lr", "baseline": False},
        ],
    },
]


def make_key(scenario: str, cfg: dict[str, Any]) -> tuple:
    """Канонический ключ конфигурации из сценария и run_config.json."""
    src = cfg.get("synthetic_label_source") or "original"
    conf = cfg.get("relabel_min_confidence")
    conf = round(float(conf), 2) if (conf is not None and src == "teacher") else None
    spr = cfg.get("synthetic_per_real")
    spr = int(spr) if (scenario == "real500_attr_1to3" and spr is not None) else None
    return (scenario, src, conf, spr)


def load_long(in_roots: list[Path]) -> pd.DataFrame:
    """Собирает строки результатов из нескольких папок в длинную таблицу.

    Папки обрабатываются в порядке аргументов. ПОСЛЕДНЯЯ папка, в которой
    встречается конфигурация, владеет ею целиком: строки этой же конфигурации
    из более ранних папок отбрасываются (включая seed, которых в новой папке
    ещё нет). Так частичный пересчёт basic на аспектных данных не смешивается
    с устаревшими seed из основного root.
    """
    rows: list[dict[str, Any]] = []

    for order, in_root in enumerate(in_roots):
        for results_csv in sorted(in_root.glob("*/seed_*/results.csv")):
            run_dir = results_csv.parent
            cfg_path = run_dir / "run_config.json"
            cfg = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.exists() else {}

            seed = cfg.get("seed")
            if seed is None and run_dir.name.startswith("seed_"):
                seed = int(run_dir.name.removeprefix("seed_"))

            try:
                df = pd.read_csv(results_csv)
            except (pd.errors.EmptyDataError, OSError):
                continue

            for _, row in df.iterrows():
                if PRIMARY_METRIC not in row or pd.isna(row.get(PRIMARY_METRIC)):
                    continue  # пропускаем упавшие сценарии

                scenario = str(row["scenario"])
                record: dict[str, Any] = {
                    "root": in_root.name,
                    "root_order": order,
                    "job": run_dir.parent.name,
                    "seed": int(seed) if seed is not None else None,
                    "scenario": scenario,
                    "key": make_key(scenario, cfg),
                    "train_size": row.get("train_size"),
                }
                for metric in METRICS:
                    record[metric] = row.get(metric)
                rows.append(record)

    long_df = pd.DataFrame(rows)
    if long_df.empty:
        return long_df

    # Последняя папка, где встречается конфигурация, владеет ею целиком:
    # отбрасываем строки этой конфигурации из всех более ранних папок.
    long_df["_key_str"] = long_df["key"].astype(str)
    max_order = long_df.groupby("_key_str")["root_order"].transform("max")
    long_df = long_df[long_df["root_order"] == max_order]
    # Дедуп внутри одной папки по (конфигурация, seed) на всякий случай.
    long_df = (
        long_df.drop_duplicates(subset=["_key_str", "seed"], keep="last")
        .drop(columns=["_key_str"])
        .reset_index(drop=True)
    )
    return long_df


def values_by_seed(long_df: pd.DataFrame, key: tuple, metric: str) -> dict[int, float]:
    """Значения метрики по seed для одной конфигурации (дедуп по seed)."""
    subset = long_df[long_df["key"] == key]
    out: dict[int, float] = {}
    for _, row in subset.iterrows():
        seed = row["seed"]
        value = row[metric]
        if seed is None or pd.isna(value):
            continue
        out.setdefault(int(seed), float(value))  # первый по порядку
    return out


def holm_adjust(pairs: list[tuple[Any, float]]) -> dict[Any, float]:
    """Поправка Холма. pairs: (id, p). NaN-значения не корректируются."""
    valid = [(key, p) for key, p in pairs if p is not None and not math.isnan(p)]
    adjusted: dict[Any, float] = {key: float("nan") for key, _ in pairs}

    valid.sort(key=lambda item: item[1])
    m = len(valid)
    running_max = 0.0
    for rank, (key, p) in enumerate(valid):
        value = min(1.0, (m - rank) * p)
        running_max = max(running_max, value)  # монотонность
        adjusted[key] = running_max
    return adjusted


def stars(p: float | None) -> str:
    if p is None or math.isnan(p):
        return ""
    if p < 0.001:
        return "***"
    if p < 0.01:
        return "**"
    if p < 0.05:
        return "*"
    return "ns"


def fmt(value: float | None, digits: int = 3, comma: bool = True) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "—"
    text = f"{value:.{digits}f}"
    return text.replace(".", ",") if comma else text


def build_summary(long_df: pd.DataFrame) -> pd.DataFrame:
    """Среднее ± отклонение по каждой конфигурации каждой таблицы."""
    rows: list[dict[str, Any]] = []
    for table in TABLE_SPECS:
        for spec in table["rows"]:
            key = spec["key"]
            record: dict[str, Any] = {
                "table": table["id"],
                "subgroup": spec["subgroup"],
                "label": spec["label"],
                "baseline": spec["baseline"],
                "scenario": key[0],
                "label_source": key[1],
                "teacher_conf": key[2],
                "synthetic_per_real": key[3],
            }
            primary = values_by_seed(long_df, key, PRIMARY_METRIC)
            record["n_seeds"] = len(primary)
            record["seeds"] = ",".join(str(s) for s in sorted(primary))

            train_sizes = long_df.loc[long_df["key"] == key, "train_size"].dropna()
            record["train_size_mean"] = float(train_sizes.mean()) if not train_sizes.empty else float("nan")

            for metric in METRICS:
                vals = list(values_by_seed(long_df, key, metric).values())
                arr = np.array(vals, dtype=float)
                record[f"{metric}_mean"] = float(arr.mean()) if arr.size else float("nan")
                record[f"{metric}_std"] = float(arr.std(ddof=1)) if arr.size >= 2 else float("nan")
            rows.append(record)
    return pd.DataFrame(rows)


def run_anova(long_df: pd.DataFrame) -> pd.DataFrame:
    """Однофакторный ANOVA по основной метрике внутри каждой таблицы."""
    rows: list[dict[str, Any]] = []
    for table in TABLE_SPECS:
        groups: list[np.ndarray] = []
        sizes: list[int] = []
        for spec in table["rows"]:
            vals = list(values_by_seed(long_df, spec["key"], PRIMARY_METRIC).values())
            if vals:
                groups.append(np.array(vals, dtype=float))
                sizes.append(len(vals))

        usable = [g for g in groups if g.size >= 2]
        if len(usable) >= 2:
            f_stat, p_value = stats.f_oneway(*usable)
            note = "" if len(usable) == len(groups) else "часть групп с n<2 исключена"
        else:
            f_stat, p_value = float("nan"), float("nan")
            note = "недостаточно данных (нужно ≥2 групп с n≥2 seed)"

        rows.append(
            {
                "table": table["id"],
                "caption": table["caption"],
                "metric": PRIMARY_METRIC,
                "n_groups": len(groups),
                "group_sizes": ",".join(map(str, sizes)),
                "F": float(f_stat) if not (isinstance(f_stat, float) and math.isnan(f_stat)) else float("nan"),
                "p_value": float(p_value) if not (isinstance(p_value, float) and math.isnan(p_value)) else float("nan"),
                "significant_0.05": (not math.isnan(p_value)) and p_value < 0.05,
                "note": note,
            }
        )
    return pd.DataFrame(rows)


def run_pairwise(long_df: pd.DataFrame) -> pd.DataFrame:
    """Парный t-тест каждой конфигурации против baseline её подгруппы."""
    rows: list[dict[str, Any]] = []
    for table in TABLE_SPECS:
        baselines = {
            spec["subgroup"]: spec["key"]
            for spec in table["rows"]
            if spec["baseline"]
        }

        raw_pairs: list[tuple[int, float]] = []  # (индекс строки, p) для Холма
        for spec in table["rows"]:
            if spec["baseline"]:
                continue
            base_key = baselines.get(spec["subgroup"])
            base_vals = values_by_seed(long_df, base_key, PRIMARY_METRIC)
            cfg_vals = values_by_seed(long_df, spec["key"], PRIMARY_METRIC)
            common = sorted(set(base_vals) & set(cfg_vals))

            base_arr = np.array([base_vals[s] for s in common], dtype=float)
            cfg_arr = np.array([cfg_vals[s] for s in common], dtype=float)

            mean_base = float(base_arr.mean()) if base_arr.size else float("nan")
            mean_cfg = float(cfg_arr.mean()) if cfg_arr.size else float("nan")
            diff = cfg_arr - base_arr

            if common and len(common) >= 2 and np.std(diff) > 0:
                t_stat, p_value = stats.ttest_rel(cfg_arr, base_arr)
                cohen_d = float(diff.mean() / diff.std(ddof=1))
                test = "paired_t"
            elif len(common) >= 2:
                # нулевая дисперсия разностей -> тест не определён
                t_stat, p_value, cohen_d, test = float("nan"), float("nan"), float("nan"), "constant_diff"
            else:
                t_stat, p_value, cohen_d, test = float("nan"), float("nan"), float("nan"), "n<2"

            row = {
                "table": table["id"],
                "subgroup": spec["subgroup"],
                "config": spec["label"],
                "baseline": next(s["label"] for s in table["rows"] if s["key"] == base_key),
                "n_paired": len(common),
                "mean_baseline": mean_base,
                "mean_config": mean_cfg,
                "delta": (mean_cfg - mean_base) if common else float("nan"),
                "test": test,
                "t_stat": float(t_stat) if not (isinstance(t_stat, float) and math.isnan(t_stat)) else float("nan"),
                "p_value": float(p_value) if not (isinstance(p_value, float) and math.isnan(p_value)) else float("nan"),
                "cohen_d": cohen_d,
            }
            rows.append(row)
            raw_pairs.append((len(rows) - 1, row["p_value"]))

        # Поправка Холма в пределах таблицы.
        adjusted = holm_adjust(raw_pairs)
        for index, p_holm in adjusted.items():
            rows[index]["p_holm"] = p_holm
            rows[index]["significant_holm_0.05"] = (not math.isnan(p_holm)) and p_holm < 0.05

    return pd.DataFrame(rows)


def write_paper_tables(
    out_dir: Path,
    summary: pd.DataFrame,
    anova: pd.DataFrame,
    pairwise: pd.DataFrame,
    comma: bool,
) -> None:
    lines: list[str] = ["# Таблицы со средним ± отклонением и значимостью", ""]
    lines.append("Значимость по парному t-тесту против baseline подгруппы, "
                 "p с поправкой Холма. Звёзды: * p<0,05, ** p<0,01, *** p<0,001, ns — незначимо.")
    lines.append("")

    pairwise_index = {(r["table"], r["config"]): r for _, r in pairwise.iterrows()}

    for table in TABLE_SPECS:
        tid = table["id"]
        lines.append(f"## {table['caption']}")
        lines.append("")
        anova_row = anova[anova["table"] == tid]
        if not anova_row.empty:
            a = anova_row.iloc[0]
            lines.append(
                f"ANOVA ({PRIMARY_METRIC}): F = {fmt(a['F'], 2, comma)}, "
                f"p = {fmt(a['p_value'], 4, comma)}"
                + (f" — {a['note']}" if a["note"] else "")
            )
            lines.append("")

        lines.append("| Состав обучения | n | Объём | F1 (макро), M ± SD | Δ | p (Холм) |")
        lines.append("| --- | ---: | ---: | ---: | ---: | ---: |")
        for spec in table["rows"]:
            row = summary[(summary["table"] == tid) & (summary["label"] == spec["label"])]
            if row.empty:
                continue
            r = row.iloc[0]
            mean = r[f"{PRIMARY_METRIC}_mean"]
            std = r[f"{PRIMARY_METRIC}_std"]
            ms = f"{fmt(mean, 3, comma)} ± {fmt(std, 3, comma)}"
            train = "—" if math.isnan(r["train_size_mean"]) else f"{int(round(r['train_size_mean']))}"

            if spec["baseline"]:
                delta, p_cell = "—", "—"
            else:
                pr = pairwise_index.get((tid, spec["label"]))
                if pr is None:
                    delta, p_cell = "—", "—"
                else:
                    delta = fmt(pr["delta"], 3, comma)
                    if pr["delta"] is not None and not math.isnan(pr["delta"]) and pr["delta"] > 0:
                        delta = "+" + delta
                    p_holm = pr.get("p_holm", float("nan"))
                    p_cell = f"{fmt(p_holm, 3, comma)} {stars(p_holm)}".strip()
            lines.append(f"| {spec['label']} | {int(r['n_seeds'])} | {train} | {ms} | {delta} | {p_cell} |")
        lines.append("")

    (out_dir / "paper_tables.md").write_text("\n".join(lines), encoding="utf-8")


# Подписи и метки для LaTeX-таблиц статьи.
LATEX_TABLES = {
    "synthetic_only": {"label": "tab:labels", "caption": "Обучение только на синтетике"},
    "full": {"label": "tab:full", "caption": "Добавление синтетики к полной реальной выборке"},
    "lowres": {"label": "tab:lowresource", "caption": "Добавление синтетики при ограниченных данных"},
}


def latex_stars(p: float | None) -> str:
    if p is None or math.isnan(p):
        return ""
    if p < 0.001:
        return r"\textsuperscript{***}"
    if p < 0.01:
        return r"\textsuperscript{**}"
    if p < 0.05:
        return r"\textsuperscript{*}"
    return ""


def latex_p(p: float, comma: bool) -> str:
    if p is None or math.isnan(p):
        return ""
    if p < 0.001:
        return "$p<0{,}001$" if comma else "$p<0.001$"
    text = f"{p:.3f}".replace(".", ",") if comma else f"{p:.3f}"
    return f"$p={text}$"


def write_latex_tables(
    out_dir: Path,
    summary: pd.DataFrame,
    anova: pd.DataFrame,
    pairwise: pd.DataFrame,
    comma: bool,
) -> None:
    """LaTeX-таблицы (booktabs) в стиле статьи: F1 как M$\\pm$SD, $\\Delta$ со звёздами."""
    pairwise_index = {(r["table"], r["config"]): r for _, r in pairwise.iterrows()}
    blocks: list[str] = [
        "% Сгенерировано models/analyze_repeated_experiments.py.",
        "% F1 (макро) приведён как среднее $\\pm$ ст. отклонение по нескольким seed.",
        "% Звёзды у $\\Delta$ — парный t-тест против baseline (поправка Холма):",
        "% * $p<0{,}05$, ** $p<0{,}01$, *** $p<0{,}001$.",
        "",
    ]

    for table in TABLE_SPECS:
        tid = table["id"]
        meta = LATEX_TABLES[tid]
        rows_present = [
            spec for spec in table["rows"]
            if not summary[(summary["table"] == tid) & (summary["label"] == spec["label"])].empty
        ]

        # Что выделить жирным: строка с максимальным средним среди небазовых,
        # если её прирост значим (p Холма < 0,05).
        best_label = None
        best_mean = -1.0
        for spec in rows_present:
            if spec["baseline"]:
                continue
            pr = pairwise_index.get((tid, spec["label"]))
            if pr is None:
                continue
            r = summary[(summary["table"] == tid) & (summary["label"] == spec["label"])].iloc[0]
            mean = r[f"{PRIMARY_METRIC}_mean"]
            p_holm = pr.get("p_holm", float("nan"))
            if (not math.isnan(mean) and mean > best_mean
                    and not math.isnan(p_holm) and p_holm < 0.05):
                best_mean, best_label = mean, spec["label"]

        anova_row = anova[anova["table"] == tid]
        anova_txt = ""
        if not anova_row.empty:
            a = anova_row.iloc[0]
            anova_txt = f" (ANOVA $F={fmt(a['F'], 1, comma)}$, {latex_p(a['p_value'], comma)})"

        blocks += [
            r"\begin{table}[t]",
            f"\\caption{{{meta['caption']}{anova_txt}}}",
            f"\\label{{{meta['label']}}}",
            r"\centering",
            r"\scriptsize",
            r"\setlength{\tabcolsep}{3.5pt}",
            r"\begin{tabular}{lrrr}",
            r"\toprule",
            r"Состав обучения & Объём & F1 (макро) & $\Delta$\\",
            r"\midrule",
        ]

        prev_subgroup = None
        for spec in rows_present:
            r = summary[(summary["table"] == tid) & (summary["label"] == spec["label"])].iloc[0]
            if prev_subgroup is not None and spec["subgroup"] != prev_subgroup:
                blocks.append(r"\addlinespace[2pt]")
            prev_subgroup = spec["subgroup"]

            mean = r[f"{PRIMARY_METRIC}_mean"]
            std = r[f"{PRIMARY_METRIC}_std"]
            std_txt = fmt(std, 3, comma) if not math.isnan(std) else "—"
            mean_txt = fmt(mean, 3, comma)
            vol = "—" if math.isnan(r["train_size_mean"]) else f"{int(round(r['train_size_mean']))}"

            if spec["baseline"]:
                delta_cell = "—"
            else:
                pr = pairwise_index.get((tid, spec["label"]))
                if pr is None or pr["delta"] is None or math.isnan(pr["delta"]):
                    delta_cell = "—"
                else:
                    sign = "+" if pr["delta"] > 0 else ""
                    delta_cell = f"{sign}{fmt(pr['delta'], 3, comma)}{latex_stars(pr.get('p_holm', float('nan')))}"

            f1_cell = f"{mean_txt}\\,$\\pm$\\,{std_txt}"
            if spec["label"] == best_label:
                f1_cell = f"\\textbf{{{mean_txt}}}\\,$\\pm$\\,{std_txt}"
                if delta_cell != "—":
                    # жирным только число дельты, звёзды оставляем обычными
                    stars_part = latex_stars(pairwise_index[(tid, spec["label"])].get("p_holm", float("nan")))
                    num_part = delta_cell[: len(delta_cell) - len(stars_part)] if stars_part else delta_cell
                    delta_cell = f"\\textbf{{{num_part}}}{stars_part}"

            blocks.append(f"{spec['label']} & {vol} & {f1_cell} & {delta_cell}\\\\")

        blocks += [r"\bottomrule", r"\end{tabular}", r"\end{table}", ""]

    (out_dir / "paper_tables.tex").write_text("\n".join(blocks), encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "--in-root",
        type=Path,
        nargs="+",
        default=[Path("model_training_results/repeated")],
        help=(
            "Одна или несколько папок с результатами run_repeated_experiments.py. "
            "При совпадении (конфигурация, seed) побеждает последняя папка — "
            "так пересчёт basic в отдельном out-root перекрывает устаревшие строки."
        ),
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=None,
        help="Куда писать сводки (по умолчанию <первый in_root>/analysis).",
    )
    parser.add_argument(
        "--dot-decimal",
        action="store_true",
        help="Использовать точку вместо запятой в paper_tables.md.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    out_dir = args.out_dir or (args.in_root[0] / "analysis")
    out_dir.mkdir(parents=True, exist_ok=True)

    long_df = load_long(args.in_root)
    if long_df.empty:
        print("[!] Не найдено результатов в: " + ", ".join(str(p) for p in args.in_root))
        print("    Сначала запустите models/run_repeated_experiments.py.")
        return

    if len(args.in_root) > 1:
        print("Папки (последняя перекрывает): " + ", ".join(p.name for p in args.in_root))

    # long_results: для прозрачности и собственных тестов.
    long_out = long_df.drop(columns=["key"]).copy()
    long_out.to_csv(out_dir / "long_results.csv", index=False, encoding="utf-8-sig")

    summary = build_summary(long_df)
    summary.to_csv(out_dir / "summary_by_config.csv", index=False, encoding="utf-8-sig")

    anova = run_anova(long_df)
    anova.to_csv(out_dir / "anova.csv", index=False, encoding="utf-8-sig")

    pairwise = run_pairwise(long_df)
    pairwise.to_csv(out_dir / "pairwise_tests.csv", index=False, encoding="utf-8-sig")

    write_paper_tables(out_dir, summary, anova, pairwise, comma=not args.dot_decimal)
    write_latex_tables(out_dir, summary, anova, pairwise, comma=not args.dot_decimal)

    # Краткая сводка в консоль.
    max_seeds = int(summary["n_seeds"].max()) if not summary.empty else 0
    print(f"Найдено seed (макс. по конфигурации): {max_seeds}")
    if max_seeds < 2:
        print("[!] По <2 seed на конфигурацию: отклонения и t-тесты посчитать нельзя.")
        print("    Запустите run_repeated_experiments.py хотя бы с 2-3 seed.")
    cols = ["table", "label", "n_seeds", f"{PRIMARY_METRIC}_mean", f"{PRIMARY_METRIC}_std"]
    print(summary[cols].round(4).to_string(index=False))
    print(f"\nСохранено в: {out_dir}")


if __name__ == "__main__":
    main()
