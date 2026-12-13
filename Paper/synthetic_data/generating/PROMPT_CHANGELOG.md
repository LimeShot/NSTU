# Prompt Changelog

## aspect_basic_static5_v2

Status: current minimal aspect/entity generation prompt for `--mode basic`.

- Keeps fixed 5-shot prompting, but balances the prepared train examples across
  sources.
- Each target label now has examples from `twitter`, `lj`, and `lenta` instead
  of being dominated by Twitter.

Purpose: keep the basic prompt deterministic without accidentally turning it
into a Twitter-only style prompt.

## aspect_basic_static5_v1

Status: previous minimal aspect/entity generation prompt for `--mode basic`.

- Replaces dynamic real-train few-shot selection with a fixed prepared block.
- Uses exactly 5 train examples per target label.
- Keeps the prompt aspect-level: `label` and `aspect_sentiment` refer to
  `aspect.text`, while no global `overall_sentiment` is requested.
- Leaves dynamic, attribute-conditioned few-shot selection enabled for
  `--mode attr`.

Purpose: make the basic aspect prompt deterministic across batches, so changes
in generation quality are less affected by per-request few-shot sampling noise.

## aspect_basic_v1

Status: previous minimal aspect/entity generation prompt for `--mode basic`.

- Reframes the basic prompt from overall sentence sentiment to aspect/entity
  sentiment.
- Keeps the basic mode free of sampled platform, region, formality, subtopic,
  context, and overall-sentiment controls.
- Requires `aspect`, `aspect_sentiment`, and `label`, where `label` remains the
  aspect-level target used for model training.
- Validates basic generations with the same explicit aspect checks as attr:
  `aspect.ner` must be `PER` or `ORG`, and `aspect.text` must appear in `text`.
- Uses aspect-formatted fallback few-shot examples and includes aspect metadata
  for real few-shot examples.

Purpose: keep a simple, low-control synthetic baseline while matching the
aspect-level label granularity of CARBSAR.

## aspect_attr_v3

Status: current aspect/entity generation prompt.

- Keeps `label` as the aspect-level target used for model training.
- Adds explicit `aspect_sentiment` and `overall_sentiment` fields so the
  global tone of the message can differ from sentiment toward the target aspect.
- Samples `overall_sentiment` independently from `label`.
- Adds `context_dependency`: messages may be self-contained or look like a
  fragment from a wider thread, topic, or discussion while still naming the
  target aspect explicitly.
- Filters generated rows when `overall_sentiment` does not match the sampled
  global tone.

Purpose: make synthetic rows closer to CARBSAR-style aspect sentiment, where
the whole utterance can sound positive/neutral/negative for reasons unrelated
to the annotated entity.

## aspect_attr_v1

Status: new direction after the aspect/entity-level pivot.

- Reframes attributed generation as aspect/entity sentiment generation.
- Keeps the existing `attr` prompt assembly path, but adds sampled `source`
  and an unweighted `aspect_ner` attribute.
- The model chooses the concrete `aspect.text`, while `aspect.ner` is constrained
  to the sampled `PER` or `ORG` value.
- Uses only CARBSAR-like sources: `twitter`, `lj`, and `lenta`.
- Treats `lenta` as news-style text, not as reader comments.
- Returns generated rows with an explicit `aspect` object:
  `{"text": "...", "ner": "PER|ORG"}`.
- Filters generated rows if `aspect` is missing, `aspect.ner` does not match
  the sampled attribute, or `aspect.text` does not explicitly appear in `text`.
- Shows real few-shot examples with `[source=...; aspect=...; ner=...]`
  metadata so the model sees that labels are aspect-level.
- Reduces requested `@` mentions to about `2%` total and encourages old-style
  text emoticons instead of modern emoji.

Purpose: make synthetic examples match the annotation granularity of CARBSAR,
where `label` is sentiment toward a target aspect entity rather than global
sentence sentiment.

## attr_real_fewshot_v5

Status: in progress after `attr_v4` evaluation.

- Uses real few-shot examples from `data/train_no_test_overlap.jsonl` by default.
- Selects few-shot examples by target label and softly conditions them on chosen attributes: platform/source, news subtopics, and aspect NER.
- Expands news and politics-oriented subtopics because the original training corpus contains many news/political messages.
- Samples dependent attributes after choosing `subtopic`: news subtopics are more likely to use `Lenta.ru comments`/`Telegram comments`, semi-formal or restrained tone, federal/international context, and an age context marked as not applicable for news/organizational accounts.
- Keeps `mention_style` at approximately `10%` mentions.
- Overwrites generated attribute fields with the sampled configuration during post-processing to avoid schema drift such as unexpected `subtopic` values or Unicode variants.

Purpose: make synthetic examples closer to the real training distribution while preserving the diversity gains from `attr_subtopic_v4`.

## attr_subtopic_v4

Status: in progress after commit `41d511b`.

- Adds a class-independent `subtopic` attribute to attributed generation.
- Keeps the existing social-media attributes: `platform`, `age_demographic`, `region_context`, `formality`, `mention_style`.
- Writes `prompt_version` to generated rows.
- Uses versioned default output names, for example `synthetic_attr_attr_subtopic_v4_openrouter.jsonl`.
- Broadens the prompt beyond people, companies, organizations, and events: generated messages may also describe everyday situations, observations, media, work/study, travel, purchases, or news discussion.
- Samples `mention_style` with a 90/5/5 distribution, so about 10% of attributed generations request a mention.

Purpose: separate new AttrPrompt-style generation from the already evaluated `attr_v3` results while reducing label leakage from sentiment-specific subtopics.

Current notes:

- `attr_v4` improves lexical and n-gram diversity over `basic_v3`, but does not yet improve real+synthetic downstream training over the real-only baseline.
- Real few-shot examples from the training split are the next preferred replacement for the current hand-written few-shot examples.
- Real train/test contain rare strong profanity markers, while current synthetic sets contain none by a strict marker check; this is a domain mismatch to discuss or address explicitly.

## attr_v3

Status: committed in `41d511b`.

- Attributed prompt controls `platform`, `age_demographic`, `region_context`, `formality`, and `mention_style`.
- Does not include `subtopic`.
- Existing reported results in `model_training_results/ruroberta_synthetic_v3` and `reports/v3_quality` correspond to this version.

## basic_v3

Status: committed in `41d511b`.

- Basic prompt controls only target sentiment, label description, few-shot examples, and common generation constraints.
