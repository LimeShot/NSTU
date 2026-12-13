# ruRoBERTa attr_v4 experiment commands

Базовая точка сравнения для no-overlap split:

```text
model_training_results/ruroberta_no_overlap_baseline/results.csv
real test_macro_f1 = 0.7138879722
```

Новый attr-набор:

```text
data/synthetic_attr_openrouter_v4.json
size = 4500
labels = 1500 / 1500 / 1500
```

## Current results

Качество данных и текущая интерпретация зафиксированы в:

```text
reports/attr_v4_quality/notes.md
reports/attr_v4_eval/dataset_metrics.csv
reports/attr_v4_eval/class_metrics.csv
```

Основные downstream-результаты:

| setup | scenario | test macro-F1 |
| --- | --- | ---: |
| no-overlap baseline | real | 0.714 |
| attr_v4 original labels | attr_synth | 0.570 |
| attr_v4 original labels | real_attr_topup | 0.705 |
| attr_v4 teacher conf 0.70 | attr_synth | 0.621 |
| attr_v4 teacher conf 0.70 | real_attr | 0.707 |

Вывод: `attr_v4` стал лучше как synthetic-only источник после teacher relabeling, но пока не улучшает real-only baseline при смешанном обучении.

Следующие идеи:

- заменить hand-written few-shot на реальные few-shot примеры из train;
- явно обсудить или моделировать редкую нецензурную лексику: в real train/test она есть, в текущей синтетике по строгой проверке нет;
- уменьшить долю вопросов и привести emoji/hashtag markers ближе к real data.

## 1. Original labels: full, balanced, topup

```bash
UV_CACHE_DIR=/tmp/uv-cache uv run python models/train_ruroberta_synthetic.py \
  --real_train_path data/train_no_test_overlap.jsonl \
  --real_test_path data/test_no_train_overlap.jsonl \
  --attr_path data/synthetic_attr_openrouter_v4.json \
  --scenarios attr_synth real_attr real_attr_balanced real_attr_topup \
  --topup_extra_per_label 200 \
  --epochs 4 \
  --batch_size 4 \
  --eval_batch_size 8 \
  --gradient_accumulation_steps 4 \
  --max_length 128 \
  --learning_rate 2e-5 \
  --weight_decay 0.01 \
  --warmup_ratio 0.06 \
  --bf16 \
  --output_dir model_training_results/ruroberta_attr_v4_original
```

## 2. Original labels: smaller topup

Если `+200` снова просаживает качество, проверить более мягкое добавление:

```bash
UV_CACHE_DIR=/tmp/uv-cache uv run python models/train_ruroberta_synthetic.py \
  --real_train_path data/train_no_test_overlap.jsonl \
  --real_test_path data/test_no_train_overlap.jsonl \
  --attr_path data/synthetic_attr_openrouter_v4.json \
  --scenarios real_attr_topup \
  --topup_extra_per_label 50 \
  --epochs 4 \
  --batch_size 4 \
  --eval_batch_size 8 \
  --gradient_accumulation_steps 4 \
  --max_length 128 \
  --learning_rate 2e-5 \
  --weight_decay 0.01 \
  --warmup_ratio 0.06 \
  --bf16 \
  --output_dir model_training_results/ruroberta_attr_v4_topup50
```

```bash
UV_CACHE_DIR=/tmp/uv-cache uv run python models/train_ruroberta_synthetic.py \
  --real_train_path data/train_no_test_overlap.jsonl \
  --real_test_path data/test_no_train_overlap.jsonl \
  --attr_path data/synthetic_attr_openrouter_v4.json \
  --scenarios real_attr_topup \
  --topup_extra_per_label 100 \
  --epochs 4 \
  --batch_size 4 \
  --eval_batch_size 8 \
  --gradient_accumulation_steps 4 \
  --max_length 128 \
  --learning_rate 2e-5 \
  --weight_decay 0.01 \
  --warmup_ratio 0.06 \
  --bf16 \
  --output_dir model_training_results/ruroberta_attr_v4_topup100
```

## 3. Teacher relabeling: balanced and topup

Teacher сначала обучается на `train_no_test_overlap`, затем переразмечает attr_v4 в памяти.

```bash
UV_CACHE_DIR=/tmp/uv-cache uv run python models/train_ruroberta_synthetic.py \
  --real_train_path data/train_no_test_overlap.jsonl \
  --real_test_path data/test_no_train_overlap.jsonl \
  --attr_path data/synthetic_attr_openrouter_v4.json \
  --synthetic_label_source teacher \
  --relabel_min_confidence 0.70 \
  --scenarios real_attr_balanced real_attr_topup \
  --topup_extra_per_label 100 \
  --epochs 4 \
  --batch_size 4 \
  --eval_batch_size 8 \
  --gradient_accumulation_steps 4 \
  --max_length 128 \
  --learning_rate 2e-5 \
  --weight_decay 0.01 \
  --warmup_ratio 0.06 \
  --bf16 \
  --output_dir model_training_results/ruroberta_attr_v4_teacher_conf70
```

## 4. Optional: max_length 256 sanity check

Запускать только для лучшего сценария из предыдущих прогонов:

```bash
UV_CACHE_DIR=/tmp/uv-cache uv run python models/train_ruroberta_synthetic.py \
  --real_train_path data/train_no_test_overlap.jsonl \
  --real_test_path data/test_no_train_overlap.jsonl \
  --attr_path data/synthetic_attr_openrouter_v4.json \
  --scenarios real_attr_balanced \
  --topup_extra_per_label 200 \
  --epochs 4 \
  --batch_size 2 \
  --eval_batch_size 4 \
  --gradient_accumulation_steps 8 \
  --max_length 256 \
  --learning_rate 2e-5 \
  --weight_decay 0.01 \
  --warmup_ratio 0.06 \
  --bf16 \
  --output_dir model_training_results/ruroberta_attr_v4_len256
```
