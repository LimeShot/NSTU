import argparse
import json
import random
import threading
import time
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from pathlib import Path
from typing import Any

from openai import OpenAIError
from pydantic import BaseModel, Field, ValidationError
from tqdm import tqdm

from clients import get_client
from config import ATTRIBUTES, GenerationConfig
from prompts import build_attribute_prompt, build_basic_prompt


_THREAD_LOCAL = threading.local()


class GeneratedItem(BaseModel):
    text: str = Field(min_length=10)
    label: str

    platform: str | None = None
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


def validate_batch(raw_text: str, expected_label: str) -> list[dict[str, Any]]:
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

        result.append(data)

    return result


def sample_attributes() -> dict[str, str]:
    return {
        key: random.choice(values)
        for key, values in ATTRIBUTES.items()
    }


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
) -> tuple[str, dict[str, str]]:
    if mode == "basic":
        return build_basic_prompt(
            sentiment=sentiment,
            batch_size=batch_size,
        ), {}

    if mode == "attr":
        attributes = sample_attributes()
        return build_attribute_prompt(
            sentiment=sentiment,
            attributes=attributes,
            batch_size=batch_size,
        ), attributes

    raise ValueError("mode должен быть basic или attr")


def generate_batch(
    mode: str,
    config: GenerationConfig,
    model: str,
    sentiment: str,
    batch_size: int,
) -> list[dict[str, Any]]:
    prompt, attributes = build_prompt(
        mode=mode,
        sentiment=sentiment,
        batch_size=batch_size,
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

            rows = validate_batch(raw, expected_label=sentiment)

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
        row["generator_provider"] = config.provider
        row["generator_model"] = model

        if mode == "attr":
            for key, value in attributes.items():
                row.setdefault(key, value)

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
    )

    output_name = args.output
    if output_name is None:
        output_name = f"synthetic_{args.mode}_{args.provider}.jsonl"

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
