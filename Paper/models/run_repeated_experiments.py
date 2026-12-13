#!/usr/bin/env python
"""Многократный запуск обучающих экспериментов статьи с разными seed.

Зачем: научный руководитель просит в таблицах приводить не только средние,
но и отклонения и проверять стат. значимость (t-test / ANOVA). Для этого
нужно по нескольку запусков на каждую конфигурацию, а не один.

Что делает скрипт: для каждой "работы" (job) из MATRIX и для каждого seed
вызывает models/train_ruroberta_synthetic.py через subprocess и складывает
результат в отдельную папку:

    <out_root>/<job_name>/seed_<seed>/results.csv

Сама логика обучения НЕ меняется — переиспользуется существующий скрипт.
Завершённые сценарии пропускаются (resume), поэтому прогон можно прерывать и
продолжать. Анализ (среднее ± отклонение, ANOVA, t-test) делает отдельный
скрипт analyze_repeated_experiments.py.

Параметры ниже подобраны под фактические прогоны (см. run_config.json и
*_experiment_commands.md), а НЕ под округлённые числа из текста статьи.
Меняйте пути к данным и гиперпараметры в блоке "НАСТРОЙКИ".
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# =========================================================================
# НАСТРОЙКИ — правьте здесь
# =========================================================================

REPO_ROOT = Path(__file__).resolve().parent.parent
TRAIN_SCRIPT = Path(__file__).resolve().parent / "train_ruroberta_synthetic.py"

# Данные. Берём те же файлы, что и в прогоне, давшем результаты статьи
# (model_training_results/ruroberta_aspect_attr_v3/run_config.json).
DATA = {
    "real_train_path": "data/train_no_test_overlap.jsonl",
    "real_test_path": "data/test_no_train_overlap.jsonl",
    "attr_path": "data/synthetic_aspect_attr_v3_batch_5.json",
    # ВНИМАНИЕ: раньше тут был synthetic_basic_openrouter_v3.json — документный
    # basic БЕЗ аспекта (0/6000 записей с aspect). Теперь используется аспектный
    # basic (prompt_version=aspect_basic_static5_v2, 4500 строк, аспект во всех).
    "basic_path": "data/synthetic_basic_aspect_static5_v2.json",
}

# Базовые гиперпараметры. Совпадают с run_config.json основного прогона.
BASE_HPARAMS = {
    "epochs": 4,
    "batch_size": 8,
    "eval_batch_size": 8,
    "gradient_accumulation_steps": 4,
    "max_length": 128,
    "learning_rate": 2e-5,
    "weight_decay": 0.01,
    "warmup_ratio": 0.06,
    "dataloader_num_workers": 2,
}

# precision: bf16 (как в статье), либо fp16, либо fp32.
PRECISION = "bf16"

# Seeds по умолчанию. 42 — исходный прогон статьи; остальные добавляют
# повторности для оценки разброса. 5 повторностей обычно достаточно для
# t-test/ANOVA; уменьшите список, если не хватает времени на GPU.
DEFAULT_SEEDS = [42, 1, 2, 3, 4]

DEFAULT_OUT_ROOT = REPO_ROOT / "model_training_results" / "repeated"


@dataclass
class Job:
    """Один вызов train_ruroberta_synthetic.py (для одного seed).

    name      — имя папки внутри out_root.
    scenarios — список сценариев для --scenarios.
    extra     — доп. аргументы (--synthetic_label_source и т.п.).
    note      — на какие таблицы статьи влияет (для людей).
    """

    name: str
    scenarios: list[str]
    extra: dict[str, Any] = field(default_factory=dict)
    note: str = ""


# Матрица экспериментов = таблицы 3-5 статьи.
#
# Один вызов учителя обучает teacher на ПОЛНОМ real train split (одинаковом
# для всех порогов уверенности), поэтому сценарии, делящие один порог,
# объединены в одну работу — это и быстрее, и точнее соответствует методике.
MATRIX: list[Job] = [
    # --- исходные метки генератора + реальный baseline ---
    Job(
        name="orig_labels",
        scenarios=["real", "basic_synth", "attr_synth"],
        extra={},  # synthetic_label_source=original по умолчанию
        note="real (baseline табл.4); basic/attr исходные метки (табл.3)",
    ),
    # --- учитель, разные пороги уверенности (только для табл.3) ---
    Job(
        name="teacher_conf00",
        scenarios=["attr_synth"],
        extra={"synthetic_label_source": "teacher", "relabel_min_confidence": 0.0},
        note="attr, учитель 0.0 (табл.3)",
    ),
    Job(
        name="teacher_conf05",
        scenarios=["attr_synth"],
        extra={"synthetic_label_source": "teacher", "relabel_min_confidence": 0.5},
        note="attr, учитель 0.5 (табл.3)",
    ),
    # --- учитель 0.7: общий порог для табл.3 (basic/attr) и табл.4 ---
    Job(
        name="teacher_conf07",
        scenarios=[
            "basic_synth",
            "attr_synth",
            "real_basic",
            "real_attr",
            "real_attr_balanced",
        ],
        extra={"synthetic_label_source": "teacher", "relabel_min_confidence": 0.7},
        note="basic/attr учитель 0.7 (табл.3); +basic/+attr/+attr баланс (табл.4)",
    ),
    # --- ограниченные данные (табл.5), учитель 0.7 ---
    Job(
        name="lowres_1to1",
        scenarios=["real500", "real500_attr_1to3"],
        extra={
            "synthetic_label_source": "teacher",
            "relabel_min_confidence": 0.7,
            "limited_real_per_label": 500,
            "synthetic_per_real": 1,
        },
        note="500/класс (baseline табл.5); + attr 1:1",
    ),
    Job(
        name="lowres_1to2",
        scenarios=["real500_attr_1to3"],
        extra={
            "synthetic_label_source": "teacher",
            "relabel_min_confidence": 0.7,
            "limited_real_per_label": 500,
            "synthetic_per_real": 2,
        },
        note="+ attr 1:2 (табл.5)",
    ),
    Job(
        name="lowres_1to3",
        scenarios=["real500_attr_1to3"],
        extra={
            "synthetic_label_source": "teacher",
            "relabel_min_confidence": 0.7,
            "limited_real_per_label": 500,
            "synthetic_per_real": 3,
        },
        note="+ attr 1:3 (табл.5)",
    ),
    # --- ТОЛЬКО базовые данные на новом аспектном basic-файле ---
    # Повторяют basic-условия из orig_labels/teacher_conf07, но изолированно,
    # чтобы пересчитать basic-числа на корректном аспектном basic, не трогая
    # уже посчитанные attr/real результаты. Запуск:
    #   --jobs basic_orig basic_teacher07
    Job(
        name="basic_orig",
        scenarios=["basic_synth"],
        extra={},  # исходные метки генератора
        note="basic, исходные метки (табл.3) — новый аспектный basic",
    ),
    Job(
        name="basic_teacher07",
        scenarios=["basic_synth", "real_basic"],
        extra={"synthetic_label_source": "teacher", "relabel_min_confidence": 0.7},
        note="basic учитель 0.7 (табл.3) + real+basic (табл.4) — новый аспектный basic",
    ),
]


# =========================================================================
# Логика
# =========================================================================


def precision_flags(precision: str) -> list[str]:
    """Преобразует precision в флаги train_ruroberta_synthetic.py."""
    if precision == "bf16":
        return ["--bf16"]
    if precision == "fp32":
        return ["--no_fp16"]
    if precision == "fp16":
        return []  # дефолт скрипта при доступной CUDA
    raise ValueError(f"Неизвестный precision: {precision!r}")


def job_uses_teacher(job: Job) -> bool:
    return job.extra.get("synthetic_label_source") == "teacher"


def build_command(
    python: str,
    job: Job,
    seed: int,
    out_dir: Path,
    precision: str,
    teacher_cache_dir: Path | None = None,
) -> list[str]:
    cmd: list[str] = [python, str(TRAIN_SCRIPT)]

    for key, value in DATA.items():
        cmd += [f"--{key}", value]

    cmd += ["--output_dir", str(out_dir)]
    cmd += ["--seed", str(seed)]
    cmd += ["--scenarios", *job.scenarios]

    for key, value in BASE_HPARAMS.items():
        cmd += [f"--{key}", str(value)]

    cmd += precision_flags(precision)

    for key, value in job.extra.items():
        cmd += [f"--{key}", str(value)]

    # Кэш teacher: общий для всех teacher-работ одного seed. Учитель обучается
    # на ПОЛНОМ real train split (одинаковом при фикс. seed/гиперпараметрах),
    # поэтому первая teacher-работа обучает и сохраняет его, остальные грузят.
    if teacher_cache_dir is not None and job_uses_teacher(job):
        cmd += ["--teacher_model_path", str(teacher_cache_dir)]

    return cmd


def completed_scenarios(out_dir: Path) -> set[str]:
    """Сценарии, для которых уже есть валидный test_macro_f1."""
    import pandas as pd  # ленивый импорт: --dry-run не требует pandas

    results_csv = out_dir / "results.csv"
    if not results_csv.exists():
        return set()

    try:
        df = pd.read_csv(results_csv)
    except (pd.errors.EmptyDataError, OSError):
        return set()

    if "scenario" not in df.columns or "test_macro_f1" not in df.columns:
        return set()

    done = df.loc[df["test_macro_f1"].notna(), "scenario"].astype(str)
    return set(done)


def job_is_complete(out_dir: Path, job: Job) -> bool:
    return set(job.scenarios).issubset(completed_scenarios(out_dir))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "--seeds",
        type=int,
        nargs="+",
        default=DEFAULT_SEEDS,
        help=f"Список seed (по умолчанию {DEFAULT_SEEDS}).",
    )
    parser.add_argument(
        "--jobs",
        nargs="+",
        default=[job.name for job in MATRIX],
        choices=[job.name for job in MATRIX],
        help="Подмножество работ для запуска (по умолчанию все).",
    )
    parser.add_argument(
        "--out-root",
        type=Path,
        default=DEFAULT_OUT_ROOT,
        help="Корневая папка для результатов повторных прогонов.",
    )
    parser.add_argument(
        "--python",
        default=sys.executable,
        help="Интерпретатор для дочерних процессов (по умолчанию текущий).",
    )
    parser.add_argument(
        "--precision",
        choices=["bf16", "fp16", "fp32"],
        default=PRECISION,
        help="Точность обучения (по умолчанию bf16, как в статье).",
    )
    parser.add_argument(
        "--no-teacher-cache",
        action="store_true",
        help=(
            "Не кэшировать teacher между teacher-работами одного seed "
            "(по умолчанию кэш включён в <out_root>/_teacher_cache/seed_<seed>)."
        ),
    )
    parser.add_argument(
        "--stop-on-error",
        action="store_true",
        help="Останавливаться при первой ошибке (по умолчанию продолжать).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Только показать команды, ничего не запускать.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    selected = [job for job in MATRIX if job.name in args.jobs]

    # Считаем общий план, чтобы было видно прогресс.
    plan: list[tuple[Job, int, Path]] = []
    for seed in args.seeds:
        for job in selected:
            out_dir = args.out_root / job.name / f"seed_{seed}"
            plan.append((job, seed, out_dir))

    print("=" * 80)
    print(f"Повторные эксперименты: {len(selected)} работ × {len(args.seeds)} seed = {len(plan)} прогонов")
    print(f"Seeds: {args.seeds}")
    print(f"Out root: {args.out_root}")
    print(f"Python: {args.python}")
    print(f"Precision: {args.precision}")
    print("=" * 80)

    failures: list[str] = []
    for index, (job, seed, out_dir) in enumerate(plan, start=1):
        tag = f"[{index}/{len(plan)}] {job.name} seed={seed}"

        if not args.dry_run and job_is_complete(out_dir, job):
            print(f"{tag}: уже готово, пропуск ({job.note})")
            continue

        out_dir.mkdir(parents=True, exist_ok=True)
        teacher_cache_dir = (
            None if args.no_teacher_cache
            else args.out_root / "_teacher_cache" / f"seed_{seed}"
        )
        cmd = build_command(args.python, job, seed, out_dir, args.precision, teacher_cache_dir)

        print("\n" + "-" * 80)
        print(f"{tag}: {job.note}")
        print("  scenarios:", " ".join(job.scenarios))
        print("  cmd:", " ".join(cmd))
        print("-" * 80)

        if args.dry_run:
            continue

        # Сохраняем команду рядом с результатом для воспроизводимости.
        (out_dir / "run_command.json").write_text(
            json.dumps({"cmd": cmd, "job": job.name, "seed": seed, "note": job.note}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        result = subprocess.run(cmd, cwd=REPO_ROOT)
        if result.returncode != 0:
            message = f"{tag} завершился с кодом {result.returncode}"
            print(f"[ERROR] {message}")
            failures.append(message)
            if args.stop_on_error:
                raise SystemExit(result.returncode)

    print("\n" + "=" * 80)
    if failures:
        print(f"Готово с ошибками ({len(failures)}):")
        for message in failures:
            print("  -", message)
    else:
        print("Готово без ошибок.")
    print(f"Дальше: проанализируйте результаты\n"
          f"  {args.python} models/analyze_repeated_experiments.py --in-root {args.out_root}")


if __name__ == "__main__":
    main()
