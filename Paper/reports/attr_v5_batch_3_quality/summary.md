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
| attr_v4 | global | 4500 | 4500 | 0 | 0.0 | 1500 | 0.3333333333333333 | 1500 | 0.3333333333333333 | 1500 | 0.3333333333333333 | 1.0 | 22.509555555555558 | 22.0 | 10.0 | 43.0 | 148.3428888888889 | 146.0 | 101293 | 12592 | 0.1243126375958852 | 101293 | 12592 | 0.1243126375958852 | 0.9344475926273288 | 96793 | 55039 | 0.5686258303802961 | 0.5448017935181263 | 92293 | 77594 | 0.8407354837311606 | 0.2303424961806421 | 0.0494853671186189 | 0.3540154695510864 |
| attr_v5 | global | 4500 | 4500 | 0 | 0.0 | 1500 | 0.3333333333333333 | 1500 | 0.3333333333333333 | 1500 | 0.3333333333333333 | 1.0 | 22.32733333333333 | 22.0 | 11.0 | 56.0 | 150.4711111111111 | 148.0 | 100473 | 14865 | 0.1479501955749305 | 100473 | 14865 | 0.1479501955749305 | 0.9214813930110576 | 95973 | 58654 | 0.6111510529002949 | 0.5004219936857242 | 91473 | 78839 | 0.8618827413553726 | 0.2015239469570255 | 0.0435284878121063 | 0.2904559969902038 |
| attr_v5_batch_3 | global | 4500 | 4500 | 0 | 0.0 | 1500 | 0.3333333333333333 | 1500 | 0.3333333333333333 | 1500 | 0.3333333333333333 | 1.0 | 21.55688888888889 | 21.0 | 10.0 | 41.0 | 144.322 | 142.0 | 97006 | 16418 | 0.1692472630558934 | 97006 | 16418 | 0.1692472630558934 | 0.9063047646537328 | 92506 | 61391 | 0.663643439344475 | 0.4414308261085767 | 88006 | 79310 | 0.9011885553257732 | 0.1487853100924936 | 0.027330517892865 | 0.2828356027603149 |
| real_train_no_overlap | global | 4847 | 4164 | 683 | 0.1409119042706829 | 970 | 0.2001237879100474 | 2201 | 0.4540953166907365 | 1676 | 0.345780895399216 | 2.269072164948453 | 18.27811017123994 | 18.0 | 2.0 | 38.0 | 127.04930885083556 | 127.0 | 88594 | 24713 | 0.2789466555297198 | 88594 | 24713 | 0.2789466555297198 | 0.8388717068875996 | 83747 | 58120 | 0.6939950087764338 | 0.4719810858896438 | 78900 | 63048 | 0.7990874524714829 | 0.3536755386565272 | 0.0074599713681918 | 0.2026378065347671 |
| real_test_no_overlap | global | 1341 | 1278 | 63 | 0.046979865771812 | 267 | 0.1991051454138702 | 614 | 0.4578672632363907 | 460 | 0.343027591349739 | 2.299625468164794 | 18.24608501118568 | 19.0 | 2.0 | 36.0 | 127.18941088739749 | 128.0 | 24468 | 10704 | 0.4374693477194703 | 24468 | 10704 | 0.4374693477194703 | 0.6826058525420958 | 23127 | 19814 | 0.8567475245384183 | 0.2340121935400181 | 21786 | 20236 | 0.9288533920866612 | 0.1309097585605434 | 0.0078366556479348 | 0.2134945541620254 |

## Failed checks

| dataset | test | status | value | details |
| --- | --- | --- | --- | --- |
| basic_v3 | length_15_40_words | fail | 115 |  |
| attr_v3 | length_15_40_words | fail | 129 |  |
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
| attr_v3 | 0.08644444444444445 | 0.0015555555555555555 | 0.0 | 0.005111111111111111 | 0.12444444444444444 | 0.044 |
| real_train | 0.002682071384361461 | 0.017949246956880546 | 0.0004126263668248401 | 0.11079017949246957 | 0.03527955436352383 | 0.06065607592325149 |
| real_test | 0.0 | 0.015659955257270694 | 0.0 | 0.1111111111111111 | 0.04548844146159582 | 0.053691275167785234 |
