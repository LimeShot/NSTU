# Pivot plan: aspect/entity-level sentiment

This note defines the new direction of the work after discovering that CARBSAR
labels sentiment toward an aspect entity rather than general sentence sentiment.

## New Task

Working task:

> LLM-based synthetic data generation for Russian aspect/entity-level sentiment
> classification.

In CARBSAR, each real example contains:

- `context.text`: source text;
- `aspect.text`: target entity mention;
- `aspect.ner`: entity type, mainly `PER` or `ORG`;
- `source`: `twitter`, `lj`, or `lenta`;
- `label`: sentiment label for the target aspect.

The classifier should therefore predict sentiment toward the given aspect, not
just the global sentiment of the whole text.

## Article Repositioning

Old framing:

> Controlled LLM generation of Russian social-media messages for sentiment
> analysis.

New framing:

> Controlled LLM generation of Russian aspect-aware sentiment examples for named
> entities in social and news texts.

The previous `basic_v3`, `attr_v4`, and `attr_v5` experiments should be kept as
non-aspect-aware baselines. Their main role is to show that surface-level
control over label, platform, region, and formality is not enough when the
underlying dataset is aspect-labeled.

## Experimental Design

### Real-data baselines

Train and evaluate `ruRoberta-large` with several input formats:

1. Text only:

   ```text
   {text}
   ```

2. Text + aspect:

   ```text
   Текст: {text}
   Аспект: {aspect.text}
   ```

3. Text + aspect + NER:

   ```text
   Текст: {text}
   Аспект: {aspect.text}
   Тип аспекта: {aspect.ner}
   ```

4. Text + aspect + NER + source:

   ```text
   Текст: {text}
   Аспект: {aspect.text}
   Тип аспекта: {aspect.ner}
   Источник: {source}
   ```

`models/train_models.py` already has the relevant flags:
`--use_aspect`, `--use_ner`, `--use_source`.

### Synthetic baselines

Keep current non-aspect-aware synthetic sets as historical baselines:

- `basic_v3`;
- `attr_v4`;
- `attr_v5`;
- teacher-filtered variants.

These are useful to answer:

> What happens when synthetic data are generated for the wrong granularity of
> sentiment?

### New aspect-aware synthetic generation

Generate new synthetic rows with explicit aspect fields:

```json
{
  "text": "...",
  "label": "positive",
  "aspect": {
    "text": "Даня",
    "ner": "PER"
  },
  "source": "twitter",
  "generation_mode": "aspect_attr",
  "prompt_version": "aspect_attr_v1"
}
```

Core prompt requirements:

- sentiment must refer to `aspect.text`, not necessarily to the whole text;
- the aspect mention must appear in `text`, possibly in an inflected form;
- use only synthetic names and organizations;
- sample `PER` more often than `ORG`, roughly following real CARBSAR;
- sample only `twitter`, `lj`, and `lenta` as sources;
- match source-specific style:
  - `twitter`: short, noisy, personal, old emoticons;
  - `lj`: longer blog-like or essay-like fragments;
  - `lenta`: news-style fragments, often more formal;
- allow realistic short examples, because many real CARBSAR texts are under
  15 words.

## Proposed Scenarios

For the aspect-aware phase, compare:

| scenario | purpose |
| --- | --- |
| `real_text_only` | old baseline, ignores aspect metadata |
| `real_aspect` | checks whether explicit aspect helps |
| `aspect_synth` | synthetic-only aspect-aware training |
| `real_aspect_synth` | augmentation with full aspect-aware synthetic data |
| `real_aspect_synth_topup` | balanced/top-up augmentation for minority classes |
| `real_aspect_synth_teacher` | teacher relabeling/filtering for synthetic rows |

Primary metric remains macro-F1 on the real CARBSAR test set.

## Expected Contribution

The article can now make a sharper methodological claim:

> Synthetic data generation must match the annotation granularity of the target
> dataset. For CARBSAR, controlling only global sentiment and surface attributes
> produces useful but limited augmentation; aspect-aware prompting is the
> appropriate next step.

This preserves previous work and turns the discovered mismatch into a central
research question rather than a failure.

## Next Implementation Steps

1. Add aspect-aware generation mode to `synthetic_data/generating`.
2. Add aspect/source fields to generated rows and validation.
3. Add source/aspect-aware few-shot selection.
4. Generate a small smoke dataset and inspect samples manually.
5. Train real-data baselines with `--use_aspect`, `--use_ner`, and
   `--use_source`.
6. Generate full `aspect_attr_v1` synthetic data.
7. Run downstream scenarios against the same real test split.
8. Update the article plan and tables after the new results exist.

