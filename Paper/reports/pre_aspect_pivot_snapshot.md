# Snapshot before aspect-aware pivot

This snapshot freezes the results obtained before switching the project from
text-level sentiment generation to aspect/entity-level sentiment generation.

The key correction is methodological: CARBSAR labels are not general sentence
sentiment labels. According to `data/data_fields.md`, `label` is "the sentiment
label for aspect". The previous experiments are therefore kept as a baseline for
non-aspect-aware synthetic data.

## Data

| dataset | size | labels | sources | aspect NER |
| --- | ---: | --- | --- | --- |
| `data/train.jsonl` | 5364 | neutral 2454, positive 1829, negative 1081 | lenta 2103, lj 1695, twitter 1566 | PER 4053, ORG 1311 |
| `data/train_no_test_overlap.jsonl` | 4847 | neutral 2201, positive 1676, negative 970 | lenta 1864, twitter 1507, lj 1476 | PER 3680, ORG 1167 |
| `data/test.jsonl` | 1341 | neutral 614, positive 460, negative 267 | lenta 500, twitter 431, lj 410 | PER 1017, ORG 324 |

Interpretation:

- the real task is aspect/entity sentiment classification;
- `PER` aspects dominate the corpus;
- `source` is limited to `twitter`, `lj`, and `lenta`;
- the real label distribution is intentionally imbalanced, especially for
  `negative`.

## Dataset Quality Metrics

Source: `reports/attr_v5_quality/dataset_metrics.csv`.

| dataset | size | duplicate rate | TTR | 2gram unique | inter-sample 2gram | avg cosine | mean words |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `basic_v3` | 6000 | 0.000 | 0.078 | 0.393 | 0.113 | 0.370 | 21.19 |
| `attr_v4` | 4500 | 0.000 | 0.124 | 0.569 | 0.049 | 0.354 | 22.51 |
| `attr_v5` | 4500 | 0.000 | 0.148 | 0.611 | 0.044 | 0.290 | 22.33 |
| `real_train_no_overlap` | 4847 | 0.141 | 0.279 | 0.694 | 0.007 | 0.215 | 18.28 |
| `real_test_no_overlap` | 1341 | 0.047 | 0.437 | 0.857 | 0.008 | 0.212 | 18.25 |

Interpretation:

- attributed generation improved lexical and n-gram diversity over the basic
  prompt;
- `attr_v5` is the best non-aspect-aware synthetic set so far;
- synthetic data remain more semantically concentrated than real data;
- real data contain normalized duplicates and much stronger lexical diversity.

## Style Marker Mismatch

Source: `reports/attr_v5_quality/style_markers.csv`.

| dataset | mentions | hashtags | emoji/emoticon | questions | exclamation |
| --- | ---: | ---: | ---: | ---: | ---: |
| `attr_v5` | 0.090 | 0.001 | 0.010 | 0.119 | 0.063 |
| `real_train` | 0.003 | 0.018 | 0.111 | 0.035 | 0.061 |
| `real_test` | 0.000 | 0.016 | 0.111 | 0.045 | 0.054 |

Interpretation:

- synthetic prompts overproduced `@` mentions and questions;
- synthetic prompts underproduced old-style emoticons and hashtags;
- exclamation frequency was close to real data.

## Downstream Results

Source: `model_training_results/analysis/combined_results.csv`.

Best run per scenario by `test_macro_f1`:

| scenario | best run | label source | train size | test macro-F1 | test weighted-F1 | test accuracy |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| `real` | `ruroberta_no_overlap_baseline` | original | 4119 | 0.7139 | 0.7225 | 0.7226 |
| `basic_synth` | `ruroberta_teacher_basic_attr_low_relabel_conf_v3` | teacher | 5931 | 0.6143 | 0.6385 | 0.6435 |
| `attr_synth` | `ruroberta_attr_v5_teacher_conf70` | teacher | 3820 | 0.6317 | 0.6511 | 0.6592 |
| `real_basic` | `ruroberta_synthetic_v3` | original | 10559 | 0.7001 | 0.7099 | 0.7099 |
| `real_attr` | `ruroberta_attr_v5_teacher_conf70` | teacher | 7939 | 0.7150 | 0.7267 | 0.7271 |
| `real_attr_topup` | `ruroberta_attr_v5_original` | original | 6213 | 0.7132 | 0.7225 | 0.7226 |
| `real_attr_balanced` | `ruroberta_attr_v5_teacher_batch_3` | teacher | 5578 | 0.7087 | 0.7137 | 0.7144 |

Interpretation:

- synthetic-only training is substantially worse than real-only training;
- attributed synthetic data are better than basic synthetic data in
  synthetic-only scenarios;
- the best mixed scenario, `real_attr` with teacher relabeling, slightly
  improves over the real-only no-overlap baseline: 0.7150 vs 0.7139 macro-F1;
- the improvement is small and should be presented as preliminary, not as a
  strong conclusion.

## Frozen Conclusion

The current experiments support this old-task conclusion:

> Non-aspect-aware LLM-generated synthetic data are not a replacement for real
> CARBSAR data. Attributed generation improves diversity and gives a small
> downstream gain in the best teacher-filtered mixed setting, but the synthetic
> data are still not aligned with the true aspect-level nature of the corpus.

These results remain useful as a baseline for the next phase.

