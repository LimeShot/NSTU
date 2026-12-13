# V3 dataset quality report

## Files

- `dataset_metrics.csv`: global diversity metrics from `evaluate_datasets.py`.
- `class_metrics.csv`: per-label diversity metrics from `evaluate_datasets.py`.
- `sanity_checks.csv`: schema, labels, duplicates, length and attribute checks.
- `attribute_distribution.csv`: attribute coverage for attributed generation.
- `overlap_report.csv`: normalized text overlap between datasets.
- `style_markers.csv`: social-media marker shares.
- `top_ngrams.csv`: most frequent 2-grams and 3-grams.

## Main metrics

| dataset | level | total | unique_texts | duplicate_count | duplicate_rate | label_count_negative | label_share_negative | label_count_neutral | label_share_neutral | label_count_positive | label_share_positive | class_imbalance_ratio | words_mean | words_median | words_min | words_max | chars_mean | chars_median | token_count | vocab_size | type_token_ratio | 1gram_count | 1gram_unique | 1gram_unique_ratio | 1gram_repetition_rate | 2gram_count | 2gram_unique | 2gram_unique_ratio | 2gram_repetition_rate | 3gram_count | 3gram_unique | 3gram_unique_ratio | 3gram_repetition_rate | inter_sample_2gram_frequency | avg_pairwise_cosine_similarity |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| real_train | global | 4847 | 4164 | 683 | 0.1409119042706829 | 970 | 0.2001237879100474 | 2201 | 0.4540953166907365 | 1676 | 0.345780895399216 | 2.269072164948453 | 18.27811017123994 | 18.0 | 2.0 | 38.0 | 127.04930885083556 | 127.0 | 88594 | 24713 | 0.2789466555297198 | 88594 | 24713 | 0.2789466555297198 | 0.8388717068875996 | 83747 | 58120 | 0.6939950087764338 | 0.4719810858896438 | 78900 | 63048 | 0.7990874524714829 | 0.3536755386565272 | 0.0074599713681918 | 0.210313931107521 |
| real_test | global | 1341 | 1278 | 63 | 0.046979865771812 | 267 | 0.1991051454138702 | 614 | 0.4578672632363907 | 460 | 0.343027591349739 | 2.299625468164794 | 18.24608501118568 | 19.0 | 2.0 | 36.0 | 127.18941088739749 | 128.0 | 24468 | 10704 | 0.4374693477194703 | 24468 | 10704 | 0.4374693477194703 | 0.6826058525420958 | 23127 | 19814 | 0.8567475245384183 | 0.2340121935400181 | 21786 | 20236 | 0.9288533920866612 | 0.1309097585605434 | 0.0078366556479348 | 0.2113180756568908 |
| synthetic_aspect_basic_static5_v2 | global | 4500 | 4499 | 1 | 0.0002222222222222 | 1500 | 0.3333333333333333 | 1500 | 0.3333333333333333 | 1500 | 0.3333333333333333 | 1.0 | 10.686444444444444 | 11.0 | 5.0 | 19.0 | 75.674 | 75.0 | 48089 | 7673 | 0.1595583189502797 | 48089 | 7673 | 0.1595583189502797 | 0.9161970513007132 | 43589 | 24188 | 0.5549106425933148 | 0.5669779072701828 | 39089 | 30355 | 0.7765611808948809 | 0.3083731996213769 | 0.0186639006198908 | 0.2223916053771972 |

## Failed checks

| dataset | test | status | value | details |
| --- | --- | --- | --- | --- |
| basic_v3 | no_normalized_duplicates | fail | 1 |  |
| basic_v3 | length_15_40_words | fail | 4257 |  |
| attr_v3 | length_15_40_words | fail | 2266 |  |
| attr_v3 | subtopic_label_cramers_v | fail | 0.13 | Lower means weaker attribute-label association. |
| real_train | balanced_labels | fail | {'neutral': 2201, 'positive': 1676, 'negative': 970} |  |
| real_train | no_normalized_duplicates | fail | 683 |  |
| real_train | length_15_40_words | fail | 1578 |  |
| real_test | balanced_labels | fail | {'neutral': 614, 'positive': 460, 'negative': 267} |  |
| real_test | no_normalized_duplicates | fail | 63 |  |
| real_test | length_15_40_words | fail | 452 |  |

## Normalized overlaps

| left_dataset | right_dataset | normalized_overlap_count | normalized_overlap_share_of_smaller |
| --- | --- | --- | --- |
| basic_v3 | attr_v3 | 0 | 0.0 |
| basic_v3 | real_train | 0 | 0.0 |
| basic_v3 | real_test | 0 | 0.0 |
| attr_v3 | real_train | 0 | 0.0 |
| attr_v3 | real_test | 0 | 0.0 |
| real_train | real_test | 0 | 0.0 |

## Style markers

| dataset | mention_share | hashtag_share | url_share | emoji_or_emoticon_share | question_share | exclamation_share |
| --- | --- | --- | --- | --- | --- | --- |
| basic_v3 | 0.00022222222222222223 | 0.0 | 0.0 | 0.0 | 0.005555555555555556 | 0.03933333333333333 |
| attr_v3 | 0.011555555555555555 | 0.00044444444444444447 | 0.0 | 0.16822222222222222 | 0.03844444444444445 | 0.05533333333333333 |
| real_train | 0.002682071384361461 | 0.017949246956880546 | 0.0004126263668248401 | 0.11079017949246957 | 0.03527955436352383 | 0.06065607592325149 |
| real_test | 0.0 | 0.015659955257270694 | 0.0 | 0.1111111111111111 | 0.04548844146159582 | 0.053691275167785234 |
