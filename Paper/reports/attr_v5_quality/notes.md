# attr_v5 quality notes

Snapshot date: 2026-05-21

## Dataset

- File: `data/synthetic_attr_openrouter_v5.json`
- Prompt version: `attr_real_fewshot_v5`
- Size: `4500`
- Labels: `1500 / 1500 / 1500`
- Normalized duplicates: `0`
- Normalized overlap with `train_no_test_overlap` and `test_no_train_overlap`: `0`

## Main quality metrics

Fresh metrics are in `reports/attr_v5_eval`.

| dataset | TTR | 2gram unique | 3gram unique | inter-sample 2gram | avg cosine |
| --- | ---: | ---: | ---: | ---: | ---: |
| basic_v3 | 0.078 | 0.393 | 0.637 | 0.113 | 0.370 |
| attr_v4 | 0.124 | 0.569 | 0.841 | 0.049 | 0.354 |
| attr_v5 | 0.148 | 0.611 | 0.862 | 0.044 | 0.290 |
| real_train_no_overlap | 0.279 | 0.694 | 0.799 | 0.007 | 0.215 |
| real_test_no_overlap | 0.437 | 0.857 | 0.929 | 0.008 | 0.212 |

Interpretation: `attr_v5` is the best synthetic set so far by lexical diversity, n-gram diversity, and semantic dispersion. It remains less diverse than real data, but the gap is smaller than for `attr_v4`.

## Attribute distribution

- News-oriented conditional sampling is visible:
  - `Lenta.ru comments`: `30.4%`
  - `Telegram comments`: `19.8%`
  - `федеральная российская повестка`: `15.8%`
  - `не применимо: новостной или организационный аккаунт`: `21.0%`
- `mention_style` is close to target:
  - no mentions: `89.9%`
  - one fictional mention: `5.3%`
  - organization mention: `4.8%`
- Attribute-label association remains weak, which is expected for class-independent subtopics:
  - `subtopic_label_cramers_v = 0.054`
  - `platform_label_cramers_v = 0.043`

## Style markers

| dataset | mention | hashtag | emoji/emoticon | question | exclamation |
| --- | ---: | ---: | ---: | ---: | ---: |
| attr_v5 | 0.090 | 0.001 | 0.010 | 0.119 | 0.063 |
| real_train_no_overlap | 0.003 | 0.018 | 0.111 | 0.035 | 0.061 |
| real_test_no_overlap | 0.000 | 0.016 | 0.111 | 0.045 | 0.054 |

Interpretation: `attr_v5` matches exclamation frequency fairly well, but still overproduces questions and underproduces hashtags and emoji/emoticons. Mentions are intentionally higher than real data because the current experiment targeted about `10%`.

## Remaining issues

- `61` generated rows violate the `15-40` word range; maximum length is `56` words.
- Strict profanity markers are still absent in `attr_v5`, while real train/test contain rare profanity markers.
- Some generated news examples contain real-world organizations or plausible real account-like mentions. This is useful for domain realism, but it conflicts with the stricter privacy/control requirement if real accounts must be avoided.
- No downstream training results exist yet for `attr_v5`.

## Suggested next step

Train the same scenarios used for `attr_v4`:

- `attr_synth`
- `real_attr`
- `real_attr_balanced`
- `real_attr_topup`
- teacher relabeling with confidence `0.70`

The key question is whether the diversity improvement from `attr_v5` translates into downstream gains over the real-only no-overlap baseline.
