# Описание приложенных данных

## data/
| Файл | Строк | Где в статье |
|------|------|--------------|
| `train_no_test_overlap.jsonl` | 4847 | Реальная обучающая часть CABSAR |
| `test_no_train_overlap.jsonl` | 1341 | Фиксированный реальный тест |
| `synthetic_attr_openrouter_v5.json` | 4500 | Табл. 1, пакет 1 |
| `synthetic_attr_openrouter_v5_batch_3.json` | 4500 | Табл. 1, пакет 3 |
| `synthetic_attr_openrouter_v5_batch_5.json` | 4500 | Табл. 1, пакет 5 |
| `synthetic_aspect_attr_v3_batch_5.json` | 4500 | Табл. 2–5, набор атрибутный |
| `synthetic_basic_aspect_static5_v2.json` | 4500 | Табл. 2–5, набор базовый |

## results/
- `tables_3-5/` — сводные таблицы 3–5: средние±SD и парные t-тесты.
- `tables_1-2_intrinsic/` — bootstrap-оценки и тесты значимости для табл. 1–2.
- `per_seed/` — сырые метрики по каждому запуску.

## paper
`paper_en.pdf` — английская версия статьи.
