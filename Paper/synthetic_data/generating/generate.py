import argparse
import json
import random
import re
import threading
import time
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from pathlib import Path
from typing import Any

from openai import OpenAIError
from pydantic import BaseModel, Field, ValidationError
from tqdm import tqdm

from clients import get_client
from config import (
    ATTRIBUTES,
    DEFAULT_AGE_WEIGHTS,
    DEFAULT_FORMALITY_WEIGHTS,
    DEFAULT_PLATFORM_WEIGHTS,
    DEFAULT_REGION_WEIGHTS,
    MENTION_STYLE_WEIGHTS,
    NEWS_AGE_WEIGHTS,
    NEWS_FORMALITY_WEIGHTS,
    NEWS_PLATFORM_WEIGHTS,
    NEWS_REGION_WEIGHTS,
    NEWS_SUBTOPICS,
    SUBTOPICS,
    GenerationConfig,
    prompt_version_for_mode,
)
from prompts import build_attribute_prompt, build_basic_prompt


_THREAD_LOCAL = threading.local()

LABEL_MAP = {
    0: "neutral",
    1: "positive",
    2: "negative",
    "0": "neutral",
    "1": "positive",
    "2": "negative",
}

NEWS_TEXT_RE = re.compile(
    r"(?i)("
    r"по словам|стало известно|сообщил|сообщила|заявил|заявила|"
    r"президент|правительств|госдум|депутат|министр|ведомств|"
    r"суд|расследован|закон|санкц|выбор|партия|"
    r"росси[ияй]|украин|москв[аеы]|кремл|фсб|мид|мвд|майдан|"
    r"чемпионат|сборн|форвард|клуб|лига"
    r")"
)

SUBTOPIC_TEXT_PATTERNS = {
    "использование сервиса или приложения": r"(?i)(сервис|прилож|сайт|аккаунт|личный кабинет|логин|оператор|тариф)",
    "общение с человеком или поддержкой": r"(?i)(позвони|звон|трубк|ответ|поддержк|написал|сказал|спросил)",
    "городское событие или мероприятие": r"(?i)(концерт|выставк|ярмарк|фестивал|мероприят|церемони|город)",
    "бытовая ситуация": r"(?i)(дом|утр|вечер|кухн|сосед|двор|урок|боле|спать)",
    "покупка или доставка": r"(?i)(купил|купила|покупк|доставк|товар|магазин|скидк|касс|заказ)",
    "учеба или работа": r"(?i)(работ|учеб|универ|школ|урок|пара|офис|коллег|началь)",
    "новость или заявление организации": r"(?i)(сообщил|заявил|организац|компан|ведомств|пресс-служб)",
    "поездка или дорога": r"(?i)(дорог|поезд|рейс|автобус|такси|метро|уезж|приех|часов|пробк)",
    "просмотр фильма, спектакля или другого медиа": r"(?i)(фильм|сериал|спектакл|театр|книг|журнал|телек|шоу|акт[её]р)",
    "изменение расписания, правил или условий": r"(?i)(расписан|правил|услови|порядок|изменен|перенес|отмен)",
    "техническая ошибка или сбой": r"(?i)(ошибк|сбой|сломал|завис|глюч|не работает|лаг|баг)",
    "вопрос о выборе услуги или товара": r"(?i)(какой|какую|выбрать|посовет|тариф|услови|товар|услуг)",
    "наблюдение за ситуацией в городе": r"(?i)(город|улиц|двор|метро|народ|вокзал|площад|пробк)",
    "пересказ чужой публикации или разговора": r"(?i)(пишут|сказал|рассказал|по словам|публикац|пост|материал)",
    "политическая новость или заявление чиновника": r"(?i)(президент|министр|чиновник|правительств|кремл|заявил|полит)",
    "обсуждение закона, правил или госрешения": r"(?i)(закон|правил|решени|госдум|порядок|запрет|штраф)",
    "выборы, партия или публичная политика": r"(?i)(выбор|партия|депутат|голосован|кампан|митинг)",
    "международная новость или санкции": r"(?i)(санкц|международ|европ|сша|украин|страны|зарубеж)",
    "новость о работе ведомства или госорганизации": r"(?i)(ведомств|фсб|мвд|мид|министерств|служб|госорган)",
    "судебное решение или расследование": r"(?i)(суд|дело|расследован|приговор|иск|адвокат|обвин)",
    "экономическая новость, цены или бюджет": r"(?i)(эконом|цен|бюджет|рубл|банк|налог|доход|расход)",
    "общественная реакция на резонансную новость": r"(?i)(реакц|обсужд|скандал|резонанс|пишут|обществен|коммент)",
}

SUBTOPIC_TEXT_RE = {
    subtopic: re.compile(pattern)
    for subtopic, pattern in SUBTOPIC_TEXT_PATTERNS.items()
}


class GeneratedAspect(BaseModel):
    text: str
    ner: str


class GeneratedItem(BaseModel):
    text: str = Field(min_length=10)
    label: str
    aspect_sentiment: str | None = None
    overall_sentiment: str | None = None
    source: str | None = None
    aspect: GeneratedAspect | None = None

    prompt_version: str | None = None
    subtopic: str | None = None
    platform: str | None = None
    target_aspect: str | None = None
    aspect_ner: str | None = None
    context_dependency: str | None = None
    age_demographic: str | None = None
    region_context: str | None = None
    formality: str | None = None
    mention_style: str | None = None


class GeneratedBatch(BaseModel):
    items: list[GeneratedItem]


def extract_json(raw_text: str) -> dict[str, Any]:
    """
    Модели иногда возвращают ```json ... ```.
    Потому что даже когда просишь JSON, они считают себя художниками.
    """
    text = raw_text.strip()

    if text.startswith("```"):
        text = text.replace("```json", "").replace("```", "").strip()

    start = text.find("{")
    end = text.rfind("}")

    if start == -1 or end == -1:
        raise ValueError(f"JSON object not found in response: {raw_text[:300]}")

    return json.loads(text[start : end + 1])


def normalize_for_match(text: str) -> str:
    return " ".join(text.lower().replace("ё", "е").split())


def has_explicit_aspect_mention(text: str, aspect_text: str) -> bool:
    return normalize_for_match(aspect_text) in normalize_for_match(text)


def validate_batch(
    raw_text: str,
    expected_label: str,
    require_aspect: bool = False,
    expected_aspect_ner: str | None = None,
    expected_overall_sentiment: str | None = None,
) -> list[dict[str, Any]]:
    parsed = extract_json(raw_text)
    batch = GeneratedBatch.model_validate(parsed)

    result = []
    for item in batch.items:
        data = item.model_dump()

        # На всякий случай фиксируем label, потому что LLM иногда решает быть творческой личностью.
        data["label"] = expected_label

        # Простая чистка
        data["text"] = " ".join(data["text"].split())

        if len(data["text"].split()) < 5:
            continue

        if require_aspect:
            aspect = data.get("aspect")
            if not isinstance(aspect, dict):
                continue

            aspect_text = str(aspect.get("text", "")).strip()
            aspect_ner = str(aspect.get("ner", "")).strip()
            if not aspect_text or aspect_ner not in {"PER", "ORG"}:
                continue

            if expected_aspect_ner is not None and aspect_ner != expected_aspect_ner:
                continue

            if not has_explicit_aspect_mention(data["text"], aspect_text):
                continue

            if expected_overall_sentiment is not None:
                overall_sentiment = (
                    str(data.get("overall_sentiment", "")).strip().lower()
                )
                if overall_sentiment not in {"positive", "neutral", "negative"}:
                    continue

                if overall_sentiment != expected_overall_sentiment:
                    continue

                data["overall_sentiment"] = overall_sentiment

            data["aspect"] = {
                "text": aspect_text,
                "ner": aspect_ner,
            }
            data["aspect_sentiment"] = expected_label
            data["target_aspect"] = aspect_text
            data["aspect_ner"] = aspect_ner

        result.append(data)

    return result


def weighted_choice(weights_by_value: dict[str, float]) -> str:
    values = list(weights_by_value)
    weights = [weights_by_value[value] for value in values]
    return random.choices(values, weights=weights, k=1)[0]


def sample_attributes() -> dict[str, str]:
    subtopic = random.choice(SUBTOPICS)
    is_news = subtopic in NEWS_SUBTOPICS
    source = weighted_choice(
        NEWS_PLATFORM_WEIGHTS if is_news else DEFAULT_PLATFORM_WEIGHTS
    )

    attributes = {
        "subtopic": subtopic,
        "platform": source,
        "source": source,
        "aspect_ner": random.choice(ATTRIBUTES["aspect_ner"]),
        "overall_sentiment": random.choice(ATTRIBUTES["overall_sentiment"]),
        "context_dependency": random.choice(ATTRIBUTES["context_dependency"]),
        "age_demographic": weighted_choice(
            NEWS_AGE_WEIGHTS if is_news else DEFAULT_AGE_WEIGHTS
        ),
        "region_context": weighted_choice(
            NEWS_REGION_WEIGHTS if is_news else DEFAULT_REGION_WEIGHTS
        ),
        "formality": weighted_choice(
            NEWS_FORMALITY_WEIGHTS if is_news else DEFAULT_FORMALITY_WEIGHTS
        ),
    }

    mention_styles = ATTRIBUTES["mention_style"]
    attributes["mention_style"] = random.choices(
        mention_styles,
        weights=[MENTION_STYLE_WEIGHTS[value] for value in mention_styles],
        k=1,
    )[0]
    return attributes


def resolve_existing_path(path: str | None) -> Path | None:
    if path is None:
        return None

    raw_path = Path(path)
    if raw_path.exists():
        return raw_path

    for parent in [Path.cwd(), *Path.cwd().parents]:
        candidate = parent / raw_path
        if candidate.exists():
            return candidate

    return raw_path


def extract_context_text(context: Any) -> str:
    if isinstance(context, dict):
        return str(context.get("text", ""))

    return ""


def is_news_like_text(text: str) -> bool:
    return bool(NEWS_TEXT_RE.search(text))


def load_few_shot_bank(path: Path | None) -> dict[str, list[dict[str, str]]]:
    if path is None:
        return {}

    if not path.exists():
        print(f"[WARN] Few-shot файл не найден: {path}. Использую встроенные примеры.")
        return {}

    bank: dict[str, list[dict[str, str]]] = {
        "positive": [],
        "neutral": [],
        "negative": [],
    }

    with path.open("r", encoding="utf-8") as file:
        for line in file:
            line = line.strip()
            if not line:
                continue

            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue

            text = row.get("text") or extract_context_text(row.get("context"))
            label = LABEL_MAP.get(row.get("label"), str(row.get("label")))
            if label not in bank or not isinstance(text, str):
                continue

            text = " ".join(text.split())
            word_count = len(text.split())
            if not 5 <= word_count <= 45:
                continue

            aspect = row.get("aspect") if isinstance(row.get("aspect"), dict) else {}
            bank[label].append(
                {
                    "text": text,
                    "source": str(row.get("source", "")),
                    "aspect": str(aspect.get("text", "")),
                    "ner": str(aspect.get("ner", "")),
                    "news_like": "1" if is_news_like_text(text) else "0",
                }
            )

    total = sum(len(items) for items in bank.values())
    if total:
        print(
            "Few-shot примеры загружены из реального train: "
            + ", ".join(f"{label}={len(items)}" for label, items in bank.items())
        )
    else:
        print(f"[WARN] В few-shot файле нет подходящих примеров: {path}")

    return bank


def few_shot_score(example: dict[str, str], attributes: dict[str, str]) -> float:
    score = 1.0
    source = example.get("source", "")
    ner = example.get("ner", "")
    platform = attributes.get("platform", "")
    subtopic = attributes.get("subtopic", "")
    mention_style = attributes.get("mention_style", "")
    news_like = example.get("news_like") == "1"
    target_is_news = subtopic in NEWS_SUBTOPICS
    subtopic_re = SUBTOPIC_TEXT_RE.get(subtopic)
    if subtopic_re and subtopic_re.search(example.get("text", "")):
        score += 3.0

    if platform == source and source in {"twitter", "lj", "lenta"}:
        score += 3.0

    if target_is_news:
        if source == "lenta":
            score += 4.0
        if news_like:
            score += 4.0
        if ner == "ORG":
            score += 1.0
    else:
        if news_like:
            score *= 0.25
        if source == "lenta" and platform != "lenta":
            score *= 0.5

    if "организации" in mention_style and ner == "ORG":
        score += 2.0
    elif mention_style == "без упоминаний" and ner == "PER":
        score += 0.5

    return score


def weighted_sample_without_replacement(
    examples: list[dict[str, str]],
    weights: list[float],
    k: int,
) -> list[dict[str, str]]:
    pool = list(zip(examples, weights, strict=True))
    selected = []

    for _ in range(min(k, len(pool))):
        index = random.choices(
            range(len(pool)),
            weights=[weight for _, weight in pool],
            k=1,
        )[0]
        example, _ = pool.pop(index)
        selected.append(example)

    return selected


def select_few_shot_examples(
    sentiment: str,
    attributes: dict[str, str],
    few_shot_bank: dict[str, list[dict[str, str]]],
    count: int,
    include_metadata: bool = False,
) -> list[str] | None:
    examples = few_shot_bank.get(sentiment, [])
    if not examples:
        return None

    subtopic = attributes.get("subtopic", "")
    target_is_news = subtopic in NEWS_SUBTOPICS
    if target_is_news:
        preferred_examples = [
            example
            for example in examples
            if example.get("news_like") == "1" or example.get("source") == "lenta"
        ]
    else:
        preferred_examples = [
            example
            for example in examples
            if example.get("news_like") != "1" and example.get("source") != "lenta"
        ]

    if len(preferred_examples) >= count:
        examples = preferred_examples

    subtopic_re = SUBTOPIC_TEXT_RE.get(subtopic)
    if subtopic_re is not None:
        matched_examples = [
            example
            for example in examples
            if subtopic_re.search(example.get("text", ""))
        ]
        if len(matched_examples) >= count:
            examples = matched_examples

    target_source = attributes.get("source") or attributes.get("platform")
    if target_source:
        source_matched_examples = [
            example
            for example in examples
            if example.get("source") == target_source
        ]
        if len(source_matched_examples) >= count:
            examples = source_matched_examples

    target_ner = attributes.get("aspect_ner")
    if target_ner:
        ner_matched_examples = [
            example
            for example in examples
            if example.get("ner") == target_ner
        ]
        if len(ner_matched_examples) >= count:
            examples = ner_matched_examples

    weights = [few_shot_score(example, attributes) for example in examples]
    selected = weighted_sample_without_replacement(examples, weights, k=count)
    if not attributes and not include_metadata:
        return [example["text"] for example in selected]

    return [
        (
            f"[source={example.get('source', '')}; "
            f"aspect={example.get('aspect', '')}; "
            f"ner={example.get('ner', '')}] {example['text']}"
        )
        for example in selected
    ]


def save_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)

    needs_newline = False
    if path.exists() and path.stat().st_size > 0:
        with path.open("rb") as file:
            file.seek(-1, 2)
            needs_newline = file.read(1) != b"\n"

    with path.open("a", encoding="utf-8") as file:
        if needs_newline:
            file.write("\n")

        for row in rows:
            file.write(json.dumps(row, ensure_ascii=False) + "\n")


def normalize_text(text: str) -> str:
    return " ".join(text.lower().split())


def deduplicate_by_text(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen = set()
    unique_rows = []

    for row in rows:
        text = normalize_text(row["text"])
        if text in seen:
            continue

        seen.add(text)
        unique_rows.append(row)

    return unique_rows


def filter_new_rows(
    rows: list[dict[str, Any]],
    seen_texts: set[str],
) -> list[dict[str, Any]]:
    unique_rows = []

    for row in rows:
        text = normalize_text(row["text"])
        if text in seen_texts:
            continue

        seen_texts.add(text)
        unique_rows.append(row)

    return unique_rows


def load_existing_rows(path: Path) -> list[dict[str, Any]]:
    if not path.exists() or path.stat().st_size == 0:
        return []

    raw_text = path.read_text(encoding="utf-8").strip()
    if not raw_text:
        return []

    try:
        parsed = json.loads(raw_text)
        if isinstance(parsed, list):
            return [row for row in parsed if isinstance(row, dict)]
        if isinstance(parsed, dict) and isinstance(parsed.get("items"), list):
            return [row for row in parsed["items"] if isinstance(row, dict)]
        if isinstance(parsed, dict):
            return [parsed]
    except json.JSONDecodeError:
        pass

    rows = []
    invalid_lines = 0
    with path.open("r", encoding="utf-8") as file:
        for line_no, line in enumerate(file, start=1):
            line = line.strip()
            if not line:
                continue

            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                invalid_lines += 1
                if invalid_lines <= 3:
                    print(f"[WARN] Пропускаю битую JSONL-строку {line_no}: {line[:120]}")
                continue

            if isinstance(row, dict):
                rows.append(row)

    if invalid_lines > 3:
        print(f"[WARN] Всего пропущено битых JSONL-строк: {invalid_lines}")

    return rows


def count_rows_by_label(
    rows: list[dict[str, Any]],
    sentiments: list[str],
) -> dict[str, int]:
    counts = {sentiment: 0 for sentiment in sentiments}

    for row in rows:
        label = row.get("label")
        if label in counts:
            counts[label] += 1

    return counts


def shorten_debug_text(text: str, limit: int = 1200) -> str:
    text = text.strip()

    if len(text) <= limit:
        return text

    return f"{text[:limit]}... [обрезано, всего символов: {len(text)}]"


def get_thread_client(config: GenerationConfig):
    client_key = (
        config.provider,
        config.request_timeout,
        config.disable_ollama_thinking,
    )
    cached_key = getattr(_THREAD_LOCAL, "client_key", None)
    cached_client = getattr(_THREAD_LOCAL, "client", None)

    if cached_client is None or cached_key != client_key:
        cached_client = get_client(
            config.provider,
            timeout=config.request_timeout,
            disable_ollama_thinking=config.disable_ollama_thinking,
        )
        _THREAD_LOCAL.client = cached_client
        _THREAD_LOCAL.client_key = client_key

    return cached_client


def build_prompt(
    mode: str,
    sentiment: str,
    batch_size: int,
    few_shot_bank: dict[str, list[dict[str, str]]],
    few_shot_count: int,
) -> tuple[str, dict[str, str]]:
    if mode == "basic":
        return build_basic_prompt(
            sentiment=sentiment,
            batch_size=batch_size,
        ), {}

    if mode == "attr":
        attributes = sample_attributes()
        examples = select_few_shot_examples(
            sentiment=sentiment,
            attributes=attributes,
            few_shot_bank=few_shot_bank,
            count=few_shot_count,
        )
        return build_attribute_prompt(
            sentiment=sentiment,
            attributes=attributes,
            batch_size=batch_size,
            few_shot_examples=examples,
        ), attributes

    raise ValueError("mode должен быть basic или attr")


def generate_batch(
    mode: str,
    config: GenerationConfig,
    model: str,
    sentiment: str,
    batch_size: int,
    few_shot_bank: dict[str, list[dict[str, str]]],
) -> list[dict[str, Any]]:
    prompt, attributes = build_prompt(
        mode=mode,
        sentiment=sentiment,
        batch_size=batch_size,
        few_shot_bank=few_shot_bank,
        few_shot_count=config.few_shot_examples_per_prompt,
    )
    rows = []

    for attempt in range(config.max_retries):
        if config.debug:
            print(
                "\n[DEBUG] Запрос к модели:",
                {
                    "mode": mode,
                    "sentiment": sentiment,
                    "attempt": attempt + 1,
                    "max_retries": config.max_retries,
                    "batch_size": batch_size,
                    "provider": config.provider,
                    "model": model,
                    "timeout_sec": config.request_timeout,
                    "disable_ollama_thinking": config.disable_ollama_thinking,
                    "attributes": attributes,
                },
                flush=True,
            )

        try:
            started_at = time.monotonic()

            if config.debug:
                print("[DEBUG] Жду ответ модели...", flush=True)

            client = get_thread_client(config)
            raw = client.generate(
                prompt=prompt,
                model=model,
                temperature=config.temperature,
                max_tokens=config.max_tokens,
            )
            elapsed = time.monotonic() - started_at

            if config.debug:
                print(f"[DEBUG] Ответ получен за {elapsed:.1f} сек.")
                print("\n[DEBUG] Сырой ответ модели:")
                print(shorten_debug_text(raw))

            rows = validate_batch(
                raw,
                expected_label=sentiment,
                require_aspect=mode in {"basic", "attr"},
                expected_aspect_ner=attributes.get("aspect_ner")
                if mode == "attr"
                else None,
                expected_overall_sentiment=attributes.get("overall_sentiment")
                if mode == "attr"
                else None,
            )

            if config.debug:
                print(f"\n[DEBUG] Валидных строк после парсинга: {len(rows)}")

            break
        except (json.JSONDecodeError, ValidationError, ValueError) as error:
            if config.debug:
                print(f"\n[DEBUG] Ошибка парсинга на попытке {attempt + 1}: {error}")

            if attempt + 1 == config.max_retries:
                print(f"\n[WARN] Не удалось распарсить ответ: {error}")
            time.sleep(1.5)
        except OpenAIError as error:
            if config.debug:
                print(f"\n[DEBUG] Ошибка запроса на попытке {attempt + 1}: {error}")

            if attempt + 1 == config.max_retries:
                print(f"\n[WARN] Не удалось получить ответ от модели: {error}")
            time.sleep(1.5)

    rows = deduplicate_by_text(rows)

    for row in rows:
        row["generation_mode"] = mode
        row["prompt_version"] = prompt_version_for_mode(mode)
        row["generator_provider"] = config.provider
        row["generator_model"] = model

        if mode == "attr":
            row["source"] = attributes["source"]

            for key, value in attributes.items():
                row[key] = value

            aspect = row.get("aspect") if isinstance(row.get("aspect"), dict) else {}
            row["target_aspect"] = str(aspect.get("text", ""))
            row["aspect_ner"] = str(aspect.get("ner", ""))

    return rows


def generate_dataset(
    mode: str,
    config: GenerationConfig,
    output_path: Path,
) -> None:
    model = (
        config.openrouter_model
        if config.provider == "openrouter"
        else config.ollama_model
    )
    few_shot_bank = load_few_shot_bank(resolve_existing_path(config.few_shot_path))

    existing_rows = load_existing_rows(output_path)
    existing_counts = count_rows_by_label(existing_rows, config.sentiments)
    seen_texts = {
        normalize_text(row["text"])
        for row in existing_rows
        if isinstance(row.get("text"), str)
    }

    if existing_rows:
        print(
            f"Найден существующий файл: {output_path}. "
            f"Продолжаю генерацию с текущими счетчиками: {existing_counts}"
        )

    workers = max(1, config.workers)
    batch_size = max(1, config.batch_size)

    for sentiment in config.sentiments:
        target_count = config.samples_per_label
        existing_count = existing_counts.get(sentiment, 0)

        if existing_count >= target_count:
            print(
                f"{mode} | {sentiment}: уже есть {existing_count}/{target_count}, "
                "пропускаю."
            )
            continue

        accepted_count = 0
        requested_in_flight = 0
        failed_batches = 0

        progress = tqdm(
            total=target_count,
            initial=min(existing_count, target_count),
            desc=f"{mode} | {sentiment}",
        )

        def current_count() -> int:
            return existing_count + accepted_count

        with ThreadPoolExecutor(max_workers=workers) as executor:
            pending: dict[Future, int] = {}

            def submit_batches() -> None:
                nonlocal requested_in_flight

                while (
                    len(pending) < workers
                    and current_count() + requested_in_flight < target_count
                ):
                    current_batch_size = min(
                        batch_size,
                        target_count - current_count() - requested_in_flight,
                    )
                    future = executor.submit(
                        generate_batch,
                        mode,
                        config,
                        model,
                        sentiment,
                        current_batch_size,
                        few_shot_bank,
                    )
                    pending[future] = current_batch_size
                    requested_in_flight += current_batch_size

                    if config.request_pause > 0:
                        time.sleep(config.request_pause)

            submit_batches()

            while pending and current_count() < target_count:
                done, _ = wait(pending, return_when=FIRST_COMPLETED)

                for future in done:
                    requested_in_flight -= pending.pop(future)

                    try:
                        rows = future.result()
                    except Exception as error:
                        rows = []
                        print(f"\n[WARN] Батч завершился ошибкой: {error}")

                    rows = filter_new_rows(rows, seen_texts)
                    needed = target_count - current_count()
                    rows = rows[:needed]

                    if rows:
                        failed_batches = 0
                        save_jsonl(output_path, rows)
                        accepted_count += len(rows)
                        progress.update(len(rows))
                    else:
                        failed_batches += 1

                        if config.debug:
                            print(
                                f"\n[DEBUG] Батч не дал новых валидных строк. "
                                f"Неудачных батчей подряд для {sentiment}: "
                                f"{failed_batches}/{config.max_failed_batches_per_label}",
                                flush=True,
                            )

                        if failed_batches >= config.max_failed_batches_per_label:
                            for pending_future in pending:
                                pending_future.cancel()
                            raise RuntimeError(
                                "Слишком много неудачных батчей подряд для "
                                f"{sentiment}: {failed_batches}. "
                                "Проверь сырой ответ с --debug, увеличь "
                                "--request-timeout/max_tokens или уменьши "
                                "--batch-size/--workers."
                            )

                submit_batches()

        progress.close()

    print(f"\nГотово. Сохранено в: {output_path}")


def main() -> None:
    default_config = GenerationConfig()

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--provider",
        choices=["openrouter", "ollama"],
        default=default_config.provider,
    )
    parser.add_argument(
        "--mode",
        choices=["basic", "attr"],
        default="attr",
    )
    parser.add_argument(
        "--samples-per-label",
        type=int,
        default=default_config.samples_per_label,
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=default_config.batch_size,
    )
    parser.add_argument(
        "--max-tokens",
        type=int,
        default=default_config.max_tokens,
        help="Максимум токенов ответа. Для thinking-моделей Ollama лучше ставить 3000-6000.",
    )
    parser.add_argument(
        "--temperature",
        type=float,
        default=default_config.temperature,
    )
    parser.add_argument(
        "--output",
        type=str,
        default=None,
    )
    parser.add_argument(
        "--openrouter-model",
        type=str,
        default=default_config.openrouter_model,
    )
    parser.add_argument(
        "--ollama-model",
        type=str,
        default=default_config.ollama_model,
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        default=default_config.debug,
        help="Печатать сырой ответ модели и детали попыток генерации.",
    )
    parser.add_argument(
        "--request-timeout",
        type=float,
        default=default_config.request_timeout,
        help="Сколько секунд ждать ответ от OpenRouter/Ollama.",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=default_config.workers,
        help="Сколько параллельных батчей генерировать одновременно.",
    )
    parser.add_argument(
        "--request-pause",
        type=float,
        default=default_config.request_pause,
        help="Пауза в секундах между отправкой батчей.",
    )
    parser.add_argument(
        "--disable-ollama-thinking",
        action="store_true",
        default=default_config.disable_ollama_thinking,
        help="Отключить reasoning/thinking у Ollama-моделей, если модель поддерживает think=false.",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Удалить существующий output-файл и начать генерацию заново.",
    )
    parser.add_argument(
        "--few-shot-path",
        type=str,
        default=default_config.few_shot_path,
        help="JSONL с реальными few-shot примерами. Если не найден, используются встроенные примеры.",
    )
    parser.add_argument(
        "--few-shot-examples-per-prompt",
        type=int,
        default=default_config.few_shot_examples_per_prompt,
        help="Сколько few-shot примеров подставлять в один промпт.",
    )

    args = parser.parse_args()

    config = GenerationConfig(
        provider=args.provider,
        samples_per_label=args.samples_per_label,
        batch_size=args.batch_size,
        max_tokens=args.max_tokens,
        temperature=args.temperature,
        openrouter_model=args.openrouter_model,
        ollama_model=args.ollama_model,
        debug=args.debug,
        request_timeout=args.request_timeout,
        workers=max(1, args.workers),
        request_pause=max(0.0, args.request_pause),
        disable_ollama_thinking=args.disable_ollama_thinking,
        few_shot_path=args.few_shot_path,
        few_shot_examples_per_prompt=max(0, args.few_shot_examples_per_prompt),
    )

    output_name = args.output
    if output_name is None:
        output_name = (
            f"synthetic_{args.mode}_"
            f"{prompt_version_for_mode(args.mode)}_"
            f"{args.provider}.jsonl"
        )

    output_path = Path(config.output_dir) / output_name

    if args.overwrite and output_path.exists():
        output_path.unlink()

    generate_dataset(
        mode=args.mode,
        config=config,
        output_path=output_path,
    )


if __name__ == "__main__":
    main()
