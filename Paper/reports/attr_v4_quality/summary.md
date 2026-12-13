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
| basic_v3 | global | 6000 | 6000 | 0 | 0.0 | 2000 | 0.3333333333333333 | 2000 | 0.3333333333333333 | 2000 | 0.3333333333333333 | 1.0 | 21.1945 | 21.0 | 10.0 | 43.0 | 137.99583333333334 | 136.0 | 127167 | 9935 | 0.0781256143496347 | 127167 | 9935 | 0.0781256143496347 | 0.963960775987481 | 121167 | 47613 | 0.3929535269504073 | 0.716308895986531 | 115167 | 73400 | 0.6373353477992828 | 0.4670695598565561 | 0.1132219258765349 | 0.3701711893081665 |
| attr_v3 | global | 6000 | 6000 | 0 | 0.0 | 2000 | 0.3333333333333333 | 2000 | 0.3333333333333333 | 2000 | 0.3333333333333333 | 1.0 | 21.82933333333333 | 21.0 | 11.0 | 44.0 | 141.77616666666663 | 139.0 | 130976 | 11277 | 0.0860997434644515 | 130976 | 11277 | 0.0860997434644515 | 0.9572669802101148 | 124976 | 55264 | 0.4421969018051466 | 0.6615590193317117 | 118976 | 84961 | 0.7141020037654653 | 0.3742435449166218 | 0.2356628326943379 | 0.3940556943416595 |
| real_train | global | 5364 | 4526 | 838 | 0.1562266964951528 | 1081 | 0.2015287099179716 | 2454 | 0.4574944071588367 | 1829 | 0.3409768829231916 | 2.2701202590194263 | 18.65995525727069 | 19.0 | 2.0 | 38.0 | 130.01416853094705 | 131.0 | 100092 | 26671 | 0.266464852335851 | 100092 | 26671 | 0.266464852335851 | 0.8496882867761659 | 94728 | 63945 | 0.6750380035469977 | 0.4942572417870112 | 89364 | 69778 | 0.7808289691598407 | 0.3774114856094177 | 0.0077478005106661 | 0.2046528756618499 |
| real_test | global | 1341 | 1278 | 63 | 0.046979865771812 | 267 | 0.1991051454138702 | 614 | 0.4578672632363907 | 460 | 0.343027591349739 | 2.299625468164794 | 18.24608501118568 | 19.0 | 2.0 | 36.0 | 127.18941088739749 | 128.0 | 24468 | 10704 | 0.4374693477194703 | 24468 | 10704 | 0.4374693477194703 | 0.6826058525420958 | 23127 | 19814 | 0.8567475245384183 | 0.2340121935400181 | 21786 | 20236 | 0.9288533920866612 | 0.1309097585605434 | 0.0078366556479348 | 0.2091962099075317 |

## Failed checks

| dataset | test | status | value | details |
| --- | --- | --- | --- | --- |
| basic_v3 | length_15_40_words | fail | 115 |  |
| attr_v3 | length_15_40_words | fail | 66 |  |
| attr_v3 | subtopic_allowed_values | fail | ['работа', 'учеба'] |  |
| attr_v3 | mention_style_allowed_values | fail | ['без упоминаний'] |  |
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
| basic_v3 | 0.0 | 0.0003333333333333333 | 0.0 | 0.005 | 0.012 | 0.018333333333333333 |
| attr_v3 | 0.10022222222222223 | 0.00044444444444444447 | 0.0 | 0.026444444444444444 | 0.11888888888888889 | 0.058444444444444445 |
| real_train | 0.002682071384361461 | 0.017949246956880546 | 0.0004126263668248401 | 0.11079017949246957 | 0.03527955436352383 | 0.06065607592325149 |
| real_test | 0.0 | 0.015659955257270694 | 0.0 | 0.1111111111111111 | 0.04548844146159582 | 0.053691275167785234 |
