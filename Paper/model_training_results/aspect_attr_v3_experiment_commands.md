# aspect_attr_v3 experiment commands

Команды ниже рассчитаны на запуск из корня репозитория:

```bash
cd /home/limeshot/NSTU/Paper
```

Если используешь не `.venv`, замени `PY=.venv/bin/python` на свой запуск,
например `PY="uv run python"`.

```bash
export PY="uv run python"
export SYNTH=data/data/synthetic_asepct_basic_v1.json
export EVAL_DIR=reports/aspect_attr_v3_eval
export QUALITY_DIR=reports/aspect_attr_v3_quality
export RUN_DIR=model_training_results/ruroberta_aspect_attr_v3
export MPLCONFIGDIR=/tmp/matplotlib-cache
mkdir -p "$MPLCONFIGDIR"
```

## 1. Smoke generation

Проверить, что новый prompt возвращает валидный JSON с `aspect_sentiment`,
`overall_sentiment` и `context_dependency`.

```bash
$PY synthetic_data/generating/generate.py \
  --mode attr \
  --provider openrouter \
  --samples-per-label 5 \
  --batch-size 5 \
  --workers 1 \
  --max-tokens 5000 \
  --request-timeout 120 \
  --few-shot-path data/train_no_test_overlap.jsonl \
  --few-shot-examples-per-prompt 3 \
  --output smoke_aspect_attr_v3.jsonl \
  --overwrite \
  --debug
```

Smoke-файл появится здесь:

```text
data/smoke_aspect_attr_v3.jsonl
```

## 2. Full generation

Основной набор: 1500 строк на класс, всего 4500.

```bash
$PY synthetic_data/generating/generate.py \
  --mode attr \
  --provider openrouter \
  --samples-per-label 1500 \
  --batch-size 5 \
  --workers 4 \
  --max-tokens 5000 \
  --temperature 0.9 \
  --request-timeout 120 \
  --request-pause 0.1 \
  --few-shot-path data/train_no_test_overlap.jsonl \
  --few-shot-examples-per-prompt 3 \
  --output "$(basename "$SYNTH")" \
  --overwrite
```

Проверить размер:

```bash
wc -l "$SYNTH"
```

## 3. Dataset metrics

Считает `dataset_metrics.csv`, `class_metrics.csv` и графики через текущий
`synthetic_data/evaluate_datasets.py`.

Первый запуск может скачать embedding-модель с Hugging Face.

```bash
MPLCONFIGDIR="$MPLCONFIGDIR" $PY synthetic_data/evaluate_datasets.py \
  --files data/train_no_test_overlap.jsonl data/test_no_train_overlap.jsonl "$SYNTH" \
  --names real_train real_test synthetic_aspect_attr_v3 \
  --output-dir "$EVAL_DIR" \
  --max-similarity-samples 500
```

## 4. Quality report

Собирает привычные sanity checks, overlap, attribute distribution, style markers
и `summary.md`.

```bash
$PY synthetic_data/analyze_v3_quality.py \
  --basic data/synthetic_basic_openrouter_v3.json \
  --attr "$SYNTH" \
  --train data/train_no_test_overlap.jsonl \
  --test data/test_no_train_overlap.jsonl \
  --metrics "$EVAL_DIR/dataset_metrics.csv" \
  --class-metrics "$EVAL_DIR/class_metrics.csv" \
  --output-dir "$QUALITY_DIR"
```

Основные файлы:

```text
reports/aspect_attr_v3_eval/dataset_metrics.csv
reports/aspect_attr_v3_eval/class_metrics.csv
reports/aspect_attr_v3_quality/summary.md
reports/aspect_attr_v3_quality/sanity_checks.csv
reports/aspect_attr_v3_quality/overlap_report.csv
```

## 5. New field distributions

Быстрая проверка новых полей, которые важны именно для `aspect_attr_v3`.

```bash
$PY - <<'PY'
import json
from collections import Counter
from pathlib import Path

path = Path("data/synthetic_aspect_attr_v3_batch_5.json")
fields = [
    "label",
    "aspect_sentiment",
    "overall_sentiment",
    "context_dependency",
    "aspect_ner",
    "source",
]
counts = {field: Counter() for field in fields}
missing = Counter()
aspect_not_in_text = 0

for line in path.read_text(encoding="utf-8").splitlines():
    if not line.strip():
        continue
    row = json.loads(line)
    for field in fields:
        value = row.get(field)
        if value is None:
            missing[field] += 1
        counts[field][str(value)] += 1

    aspect = row.get("aspect") if isinstance(row.get("aspect"), dict) else {}
    aspect_text = str(aspect.get("text", ""))
    text = str(row.get("text", ""))
    if aspect_text and aspect_text.casefold().replace("ё", "е") not in text.casefold().replace("ё", "е"):
        aspect_not_in_text += 1

for field in fields:
    print(field, dict(counts[field]))
print("missing", dict(missing))
print("aspect_not_in_text", aspect_not_in_text)
PY
```

## 6. Training dry run

Проверяет, что сценарии собираются, но не запускает обучение.

```bash
$PY models/train_ruroberta_synthetic.py \
  --real_train_path data/train_no_test_overlap.jsonl \
  --real_test_path data/test_no_train_overlap.jsonl \
  --attr_path "$SYNTH" \
  --scenarios real attr_synth real_attr real_attr_balanced real_attr_topup \
  --topup_extra_per_label 200 \
  --batch_size 8 \
  --eval_batch_size 8 \
  --gradient_accumulation_steps 4 \
  --max_length 128 \
  --bf16 \
  --output_dir "$RUN_DIR" \
  --dry_run
```

## 7. Main ruRoBERTa training

Вход модели: `text + aspect`. `ner` и `source` не передаются в `input_text`.

Если `results.csv` уже существует, скрипт пропустит завершенные сценарии.
Чтобы начать заново, добавь `--overwrite_results`.

```bash
$PY models/train_ruroberta_synthetic.py \
  --real_train_path data/train_no_test_overlap.jsonl \
  --real_test_path data/test_no_train_overlap.jsonl \
  --attr_path "$SYNTH" \
  --scenarios real attr_synth real_attr real_attr_balanced real_attr_topup \
  --topup_extra_per_label 200 \
  --epochs 4 \
  --batch_size 8 \
  --eval_batch_size 8 \
  --gradient_accumulation_steps 4 \
  --max_length 128 \
  --learning_rate 2e-5 \
  --weight_decay 0.01 \
  --warmup_ratio 0.06 \
  --bf16 \
  --output_dir "$RUN_DIR"
```

Результаты:

```text
model_training_results/ruroberta_aspect_attr_v3/results.csv
model_training_results/ruroberta_aspect_attr_v3/*/reports/metrics.json
model_training_results/ruroberta_aspect_attr_v3/*/reports/classification_report_test.json
```

## 8. Text-only baseline

Тот же набор и сценарии, но без добавления `aspect` во вход модели.
Нужен, чтобы проверить пользу `text + aspect`.

```bash
$PY models/train_ruroberta_synthetic.py \
  --real_train_path data/train_no_test_overlap.jsonl \
  --real_test_path data/test_no_train_overlap.jsonl \
  --attr_path "$SYNTH" \
  --scenarios real attr_synth real_attr \
  --text_only \
  --epochs 4 \
  --batch_size 8 \
  --eval_batch_size 8 \
  --gradient_accumulation_steps 4 \
  --max_length 128 \
  --learning_rate 2e-5 \
  --weight_decay 0.01 \
  --warmup_ratio 0.06 \
  --bf16 \
  --output_dir model_training_results/ruroberta_aspect_attr_v3_text_only
```

## 9. Optional teacher relabeling

Teacher обучается на real train split, затем переразмечает синтетику.
Запуск дорогой: используй после основного `original labels` прогона.

```bash
$PY models/train_ruroberta_synthetic.py \
  --real_train_path data/train_no_test_overlap.jsonl \
  --real_test_path data/test_no_train_overlap.jsonl \
  --attr_path "$SYNTH" \
  --synthetic_label_source teacher \
  --relabel_min_confidence 0.70 \
  --scenarios attr_synth real_attr real_attr_balanced real_attr_topup \
  --topup_extra_per_label 200 \
  --epochs 4 \
  --batch_size 8 \
  --eval_batch_size 8 \
  --gradient_accumulation_steps 4 \
  --max_length 128 \
  --learning_rate 2e-5 \
  --weight_decay 0.01 \
  --warmup_ratio 0.06 \
  --bf16 \
  --output_dir model_training_results/ruroberta_aspect_attr_v3_teacher_conf70
```

## 10. Low-resource 1:3 real/synthetic

Сценарий `real500_attr_1to3`: до 500 real-примеров на класс и до 1500
synthetic-примеров на тот же класс. Итого примерно `1500 real + 4500 synthetic`.

Original labels:

```bash
$PY models/train_ruroberta_synthetic.py \
  --real_train_path data/train_no_test_overlap.jsonl \
  --real_test_path data/test_no_train_overlap.jsonl \
  --attr_path "$SYNTH" \
  --synthetic_label_source teacher \
  --relabel_min_confidence 0.70 \
  --scenarios real500 real500_attr_1to3 \
  --limited_real_per_label 500 \
  --synthetic_per_real 3 \
  --epochs 4 \
  --batch_size 8 \
  --eval_batch_size 8 \
  --gradient_accumulation_steps 4 \
  --max_length 128 \
  --learning_rate 2e-5 \
  --weight_decay 0.01 \
  --warmup_ratio 0.06 \
  --bf16 \
  --output_dir model_training_results/ruroberta_aspect_attr_v3_low_resource_1to3
```

Teacher relabeling:

```bash
$PY models/train_ruroberta_synthetic.py \
  --real_train_path data/train_no_test_overlap.jsonl \
  --real_test_path data/test_no_train_overlap.jsonl \
  --attr_path "$SYNTH" \
  --synthetic_label_source teacher \
  --relabel_min_confidence 0.70 \
  --scenarios real500 real500_attr_1to3 \
  --limited_real_per_label 500 \
  --synthetic_per_real 3 \
  --epochs 4 \
  --batch_size 8 \
  --eval_batch_size 8 \
  --gradient_accumulation_steps 4 \
  --max_length 128 \
  --learning_rate 2e-5 \
  --weight_decay 0.01 \
  --warmup_ratio 0.06 \
  --bf16 \
  --output_dir model_training_results/ruroberta_aspect_attr_v3_teacher_low_resource_1to3
```

## 11. Summarize training results

Собирает общую таблицу по всем запускам и per-class метрики.

```bash
$PY models/summarize_training_results.py \
  --input-dir model_training_results \
  --output-dir model_training_results/analysis
```

Файлы:

```text
model_training_results/analysis/combined_results.csv
model_training_results/analysis/per_class_results.csv
model_training_results/analysis/relabeling_summary.csv
```

## 12. Quick result views

```bash
$PY - <<'PY'
import pandas as pd

paths = [
    "model_training_results/ruroberta_aspect_attr_v3/results.csv",
    "model_training_results/ruroberta_aspect_attr_v3_text_only/results.csv",
    "model_training_results/ruroberta_aspect_attr_v3_teacher_conf70/results.csv",
    "model_training_results/ruroberta_aspect_attr_v3_low_resource_1to3/results.csv",
    "model_training_results/ruroberta_aspect_attr_v3_teacher_low_resource_1to3/results.csv",
]

for path in paths:
    try:
        df = pd.read_csv(path)
    except FileNotFoundError:
        continue
    print("\\n" + path)
    print(df[[
        "scenario",
        "train_size",
        "test_macro_f1",
        "test_weighted_f1",
        "test_accuracy",
    ]].sort_values("test_macro_f1", ascending=False).round(4).to_string(index=False))
PY
```

## 13. Minimal order

Если не хочется думать, запускай в таком порядке:

1. `Smoke generation`
2. `Full generation`
3. `Dataset metrics`
4. `Quality report`
5. `Training dry run`
6. `Main ruRoBERTa training`
7. `Summarize training results`
