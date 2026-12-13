# attr_v5_batch_5 quality notes

Data file: `data/synthetic_attr_openrouter_v5_batch_5.json`

Prompt version in rows: `attr_real_fewshot_v5`

Important naming caveat: `analyze_v3_quality.py` writes the attributed input as
`attr_v3` in some report tables. In this report directory, `attr_v3` means
`attr_v5_batch_5`.

## Main result

The batch size 5 generation is valid and balanced:

- 4500 rows.
- 1500 positive, 1500 neutral, 1500 negative.
- 0 normalized duplicates.
- 0 normalized overlap with train/test.
- All attributed columns are present and use allowed values.

Compared with the earlier v5 runs, batch size 5 gives the strongest lexical
diversity:

| dataset | TTR | unique 2-grams | unique 3-grams | inter-sample 2gram freq | avg pairwise cosine |
| --- | ---: | ---: | ---: | ---: | ---: |
| attr_v5 | 0.148 | 0.611 | 0.862 | 0.044 | 0.290 |
| attr_v5_batch_3 | 0.169 | 0.664 | 0.901 | 0.027 | 0.283 |
| attr_v5_batch_5 | 0.181 | 0.692 | 0.916 | 0.020 | 0.267 |

## Main issues

- Length check fails more strongly than before: 341 attributed examples are
  outside the 15-40 word range, all of them short by a quick diagnostic check.
- Attribute-label dependence is higher than desired for `subtopic`
  (`Cramer's V = 0.138`) and `region_context` (`Cramer's V = 0.1107`).
- Questions remain overrepresented: 0.130 vs 0.035-0.045 in real data.
- Emoji/emoticons remain underrepresented: 0.006 vs 0.111 in real data.
- Hashtags remain underrepresented: 0.0002 vs about 0.016-0.018 in real data.
- Explicit author gender remains skewed toward masculine forms by a simple
  marker check: 440 masculine vs 72 feminine explicit markers.

## Interpretation

Batch size 5 is the strongest setting so far for lexical diversity, but it also
weakens format control. It is a useful training ablation: if downstream metrics
improve, the diversity gain may be worth the noisier length compliance. If
downstream metrics do not improve, batch size 3 is probably the better compromise
among the current generated sets.
