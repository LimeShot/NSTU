# attr_v4 quality notes

Snapshot date: 2026-05-21

## Current achievements

- `attr_v4` generated `4500` synthetic messages with balanced labels: `1500 / 1500 / 1500`.
- All rows have `prompt_version = attr_subtopic_v4` and `generation_mode = attr`.
- Normalized duplicate count is `0`.
- Normalized overlap with `train_no_test_overlap` and `test_no_train_overlap` is `0`.
- `mention_style` sampling now works as intended: approximately `10%` of attributed generations request a mention.
- Class-independent `subtopic` improved lexical and n-gram diversity compared with `basic_v3`.

## Diversity metrics

Fresh metrics are in `reports/attr_v4_eval`.

| dataset | TTR | 2gram unique | 3gram unique | inter-sample 2gram | avg cosine |
| --- | ---: | ---: | ---: | ---: | ---: |
| basic_v3 | 0.078 | 0.393 | 0.637 | 0.113 | 0.370 |
| attr_v4 | 0.124 | 0.569 | 0.841 | 0.049 | 0.354 |
| real_train_no_overlap | 0.279 | 0.694 | 0.799 | 0.007 | 0.209 |
| real_test_no_overlap | 0.437 | 0.857 | 0.929 | 0.008 | 0.203 |

Interpretation: `attr_v4` is substantially more diverse than `basic_v3`, but synthetic texts are still more semantically clustered than real social media messages.

## Downstream results

Baseline real-only on the no-overlap split:

| scenario | test macro-F1 |
| --- | ---: |
| real | 0.714 |

`attr_v4` with original labels:

| scenario | test macro-F1 |
| --- | ---: |
| attr_synth | 0.570 |
| real_attr | 0.704 |
| real_attr_balanced | 0.696 |
| real_attr_topup | 0.705 |

`attr_v4` with teacher relabeling at confidence `0.70`:

| scenario | test macro-F1 |
| --- | ---: |
| attr_synth | 0.621 |
| real_attr | 0.707 |
| real_attr_balanced | 0.705 |
| real_attr_topup | 0.704 |

Interpretation: teacher relabeling improves synthetic-only training, but adding `attr_v4` to real training data still does not outperform the real-only baseline.

## Observed limitations

- `attr_v4` contains a few schema inconsistencies: `subtopic` values `работа` and `учеба`, plus one Unicode variant of `без упоминаний`.
- Questions are overrepresented: `question_share = 0.119` for `attr_v4` versus about `0.035-0.045` in real data.
- Emoji/emoticons are underrepresented: `0.026` for `attr_v4` versus about `0.111` in real data.
- Hashtags are underrepresented: `0.0004` for `attr_v4` versus about `0.016-0.018` in real data.
- Strong profanity markers are present in real data but absent from generated data: about `0.76%` of `real_train_no_overlap`, `0.52%` of `real_test_no_overlap`, and `0%` of `attr_v4`/`basic_v3` by a strict marker check.

## Next prompt/data ideas

- Use real few-shot examples sampled from the training split instead of hand-written few-shot examples. Implemented for the next prompt version `attr_real_fewshot_v5`.
- Add more news and politics-oriented subtopics. Implemented for `attr_real_fewshot_v5`.
- Make attribute sampling conditional on the selected subtopic, for example reducing the role of author age for news/organizational messages. Implemented for `attr_real_fewshot_v5`.
- Consider preserving a small amount of coarse/informal language, including rare profanity, if the research setup allows it. Partially addressed in the prompt wording for `attr_real_fewshot_v5`.
- Reduce the tendency to generate questions.
- Add a post-processing step that overwrites generated attribute fields with the sampled attribute configuration, instead of trusting the model to echo attributes exactly. Implemented for `attr_real_fewshot_v5`.
