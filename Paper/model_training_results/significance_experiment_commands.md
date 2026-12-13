# Повторные прогоны для отклонений и стат. тестов (табл. 3–5)

Эти команды отвечают на правку научного руководителя (п. 3): приводить в
таблицах не только средние, но и **отклонения**, и проверять значимость
различий (**t-test / ANOVA**). Для этого нужно по нескольку прогонов обучения
на каждую конфигурацию, а не один.

Два скрипта:

- `models/run_repeated_experiments.py` — гоняет обучение по нескольким seed,
  переиспользуя `models/train_ruroberta_synthetic.py` (логика обучения не
  меняется). Результаты ложатся в `model_training_results/repeated/<job>/seed_<S>/`.
- `models/analyze_repeated_experiments.py` — считает среднее ± SD, ANOVA внутри
  каждой таблицы и парные t-тесты против baseline (поправка Холма), и формирует
  готовые таблицы.

Параметры в скриптах взяты из **фактических** `run_config.json`
(attr-набор `synthetic_aspect_attr_v3_batch_5.json`, batch 8, bf16, lr 2e-5,
4 эпохи), а не из округлённых чисел в тексте статьи. Если реальные эксперименты
шли с другими файлами/гиперпараметрами — поправьте блок «НАСТРОЙКИ» в
`run_repeated_experiments.py`.

## Что к какой таблице относится

| job в скрипте | сценарии | таблица статьи |
| --- | --- | --- |
| `orig_labels` | real, basic_synth, attr_synth | табл. 4 (baseline «Только реальные»), табл. 3 (исходные метки) |
| `teacher_conf00/05` | attr_synth | табл. 3 (учитель 0,0 / 0,5) |
| `teacher_conf07` | basic_synth, attr_synth, real_basic, real_attr, real_attr_balanced | табл. 3 (учитель 0,7) и табл. 4 (добавление к полной выборке) |
| `lowres_1to1/2/3` | real500, real500_attr_1to3 | табл. 5 (ограниченные данные, 1:1/1:2/1:3) |

> Таблицы 1–2 — это внутренние характеристики корпуса (длина, TTR, n-граммы,
> косинус), а не обучение. Для них «отклонение» считается иначе (бутстрап по
> объектам / несколько генераций), это отдельная задача — см. в конце.

## 0. Интерпретатор

Среда `.venv` сейчас сломана (базовый python3.12 удалён, в системе python3.14).
Запускайте через `uv`, тогда дочерние процессы унаследуют тот же интерпретатор:

```bash
cd /home/limeshot/NSTU/Paper
export PY="uv run python"           # или путь к рабочему python с torch+scipy
```

## 1. Проверка плана (ничего не запускает)

```bash
$PY models/run_repeated_experiments.py --dry-run
```

## 2. Запуск повторных прогонов

Полный прогон — 7 работ × 5 seed. Это много времени на GPU
(каждая работа с учителем доучивает teacher + сценарии). Рекомендации ниже.

```bash
# Полный набор, 5 seed (по умолчанию seed = 42 1 2 3 4)
$PY models/run_repeated_experiments.py
```

Резюмируемость: завершённые сценарии пропускаются, прогон можно прерывать
(Ctrl+C) и запускать снова — продолжит с места.

Полезные варианты:

```bash
# Сначала прогнать пайплайн на 2 seed (быстрая проверка, что всё считается)
$PY models/run_repeated_experiments.py --seeds 42 1

# Только одна таблица (например, low-resource — самая дешёвая)
$PY models/run_repeated_experiments.py --jobs lowres_1to1 lowres_1to2 lowres_1to3

# Меньше памяти GPU: fp16 или fp32
$PY models/run_repeated_experiments.py --precision fp16

# Остановиться на первой ошибке
$PY models/run_repeated_experiments.py --stop-on-error
```

## 3. Анализ (среднее ± SD, ANOVA, t-test)

```bash
$PY models/analyze_repeated_experiments.py
```

### Пересчёт basic на аспектных данных

Старый `synthetic_basic_openrouter_v3.json` был документным basic БЕЗ аспекта.
Корректный basic пересчитывается отдельными джобами в отдельный out-root:

```bash
$PY models/run_repeated_experiments.py \
  --jobs basic_orig basic_teacher07 \
  --out-root model_training_results/repeated_basic_aspect
```

Анализатор принимает несколько `--in-root`; при совпадении (конфигурация, seed)
**побеждает последняя папка**, поэтому новые basic-строки перекрывают устаревшие
в основном root (это касается строк `basic_synth` и `real_basic` в табл. 3-4):

```bash
$PY models/analyze_repeated_experiments.py \
  --in-root model_training_results/repeated model_training_results/repeated_basic_aspect
```

> attr / real / lowres берутся из основного `repeated`; basic — из
> `repeated_basic_aspect`. Старые basic-строки в `repeated/orig_labels` и
> `repeated/teacher_conf07` можно не удалять — они автоматически перекрываются.
> Для табл. 2 (внутренние метрики) тоже подставьте новый аспектный basic-файл.

Результаты в `<первый in-root>/analysis/` (по умолчанию `model_training_results/repeated/analysis/`):

```text
long_results.csv       — все (конфигурация, seed, метрики) для своих проверок
summary_by_config.csv  — среднее, SD, n по каждой конфигурации
anova.csv              — однофакторный ANOVA по каждой таблице (F, p)
pairwise_tests.csv     — парные t-тесты против baseline (t, p, Холм, Cohen's d)
paper_tables.md        — готовые таблицы «M ± SD, Δ, p» для вставки в статью
```

По умолчанию десятичная запятая (как в статье). Для точки: `--dot-decimal`.

## Методические заметки (для раздела статьи)

- **Повторность по seed.** Меняется только `--seed`: он задаёт init модели,
  порядок данных, train/val split и (для teacher-режимов) обучение учителя.
  Тестовая выборка фиксирована (`test_no_train_overlap.jsonl`), поэтому SD
  отражает стохастичность обучения всего пайплайна.
- **ANOVA** — внутри каждой таблицы по основной метрике (macro-F1) проверяет,
  есть ли вообще различия между конфигурациями.
- **Парный t-тест** (`ttest_rel`) сравнивает каждую конфигурацию с её baseline
  по совпадающим seed; поправка Холма — на множественные сравнения внутри
  таблицы. Cohen's d — размер эффекта.
- **Сколько seed.** 5 — комфортно для t-test/ANOVA; минимум 3. На 2 seed SD
  посчитается, но тесты будут слабомощными.
- Если правите матрицу/гиперпараметры в `run_repeated_experiments.py`,
  синхронно правьте `TABLE_SPECS` в `analyze_repeated_experiments.py`
  (там же заданы подписи строк и baseline для каждой таблицы).

## Таблицы 1–2 (внутренние характеристики) — бутстрап

Это свойства корпуса, не обучения, поэтому seed-повторность к ним неприменима.
Отклонения даёт `synthetic_data/bootstrap_intrinsic_metrics.py`: для каждой
метрики — оценка ± SD (бутстрап по объектам) и 95% ДИ, плюс попарные сравнения
наборов (средняя длина — критерий Уэлча; TTR / n-граммы / косинус —
бутстрап-тест разности).

Таблица 2 (наборы):

```bash
$PY synthetic_data/bootstrap_intrinsic_metrics.py \
  --files data/synthetic_basic_openrouter_v3.json \
          data/synthetic_aspect_attr_v3_batch_5.json \
          data/train_no_test_overlap.jsonl \
  --names "Базовый синтетический" "Атрибутивный синтетический" "Реальный обучающий" \
  --output-dir reports/intrinsic_bootstrap \
  --bootstrap 1000
```

Таблица 1 (размер пакета 1/3/5). Файлы подтверждены сопоставлением метрик с
таблицей статьи (один промпт `attr_real_fewshot_v5`, по 4500, отличие — batch):
batch 1 = `synthetic_attr_openrouter_v5.json`,
batch 3 = `synthetic_attr_openrouter_v5_batch_3.json`,
batch 5 = `synthetic_attr_openrouter_v5_batch_5.json`.

```bash
$PY synthetic_data/bootstrap_intrinsic_metrics.py \
  --files data/synthetic_attr_openrouter_v5.json \
          data/synthetic_attr_openrouter_v5_batch_3.json \
          data/synthetic_attr_openrouter_v5_batch_5.json \
  --names "Пакет 1" "Пакет 3" "Пакет 5" \
  --output-dir reports/intrinsic_bootstrap_batch --bootstrap 1000
```

> Лексическая часть уже посчитана (`reports/intrinsic_bootstrap_batch/`): SD ≤0,07
> слова и ≤0,004 для долей n-грамм; рост TTR и 2-грамм значим на всех шагах
> (p<0,001), 3-граммы 3→5 — незначимо. Косинус требует модель эмбеддингов —
> запустите команду выше без `--skip-cosine` в рабочем окружении.

> ВАЖНО: фактические значения attr/real совпали с табл. 2 статьи, а «базовый»
> в статье посчитан по другому файлу, чем `synthetic_basic_openrouter_v3.json`.
> Подставьте файлы, реально использованные для статьи.

Метрики совпадают по определению с `synthetic_data/evaluate_datasets.py`.
Косинусную близость можно отключить (`--skip-cosine`), если не нужна модель
эмбеддингов. По умолчанию десятичная запятая; точка — `--dot-decimal`.
