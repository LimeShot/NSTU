# attr_v5_batch_3 quality notes

Data file: `data/synthetic_attr_openrouter_v5_batch_3.json`

Prompt version in rows: `attr_real_fewshot_v5`

Important naming caveat: `analyze_v3_quality.py` writes the attributed input as
`attr_v3` in some report tables. In this report directory, `attr_v3` means
`attr_v5_batch_3`.

## Main result

The batch size 3 generation is valid and balanced:

- 4500 rows.
- 1500 positive, 1500 neutral, 1500 negative.
- 0 normalized duplicates.
- 0 normalized overlap with train/test.
- All attributed columns are present and use allowed values.

Compared with the previous `attr_v5` run, this batch size 3 generation improves
lexical diversity:

| dataset | TTR | unique 2-grams | unique 3-grams | inter-sample 2gram freq | avg pairwise cosine |
| --- | ---: | ---: | ---: | ---: | ---: |
| attr_v5 | 0.148 | 0.611 | 0.862 | 0.044 | 0.290 |
| attr_v5_batch_3 | 0.169 | 0.664 | 0.901 | 0.027 | 0.283 |

## Main issues

- Length check fails: 129 attributed examples are outside the 15-40 word range.
  This is a warning rather than a blocker: the violations are a small share of
  the synthetic set and are mostly short social-media-like messages.
- Questions remain overrepresented: 0.124 vs 0.035-0.045 in real data.
- Emoji/emoticons remain underrepresented: 0.005 vs 0.111 in real data.
- Hashtags remain underrepresented: 0.0016 vs about 0.016-0.018 in real data.
- Explicit author gender remains skewed toward masculine forms by a simple marker check.

## Interpretation

Batch size 3 is a stronger diversity setting than the earlier v5 generation in
this run. The length check should be treated as a minor format warning, not as
evidence that the data are unusable. The current training run is useful as an
ablation: it tests whether the diversity gain from a larger generation batch
helps downstream performance despite a small increase in format violations.
