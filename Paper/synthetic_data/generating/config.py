from dataclasses import dataclass, field


@dataclass
class GenerationConfig:
    # provider: "openrouter" или "ollama"
    provider: str = "openrouter"

    # OpenRouter model examples:
    # "google/gemini-2.0-flash-001"
    # "openai/gpt-4o-mini"
    # "anthropic/claude-3.5-haiku"
    # "meta-llama/llama-3.1-70b-instruct"
    openrouter_model: str = "deepseek/deepseek-v4-flash"

    # Ollama model examples:
    # "qwen2.5:7b-instruct"
    # "llama3.1:8b-instruct"
    # "gemma2:9b-instruct"
    ollama_model: str = "qwen3.5:9b"

    output_dir: str = "data"

    # labels под задачу тональности
    sentiments: list[str] = field(
        default_factory=lambda: ["positive", "neutral", "negative"]
    )

    samples_per_label: int = 100

    temperature: float = 0.9
    max_tokens: int = 5000

    # Сколько секунд ждать ответ от LLM API/Ollama
    request_timeout: float = 120.0

    # Сколько параллельных батчей генерировать одновременно
    workers: int = 4

    # Небольшая пауза между отправкой батчей, чтобы мягче проходить rate limits
    request_pause: float = 0.1

    # Отключать reasoning/thinking у Ollama-моделей, которые поддерживают этот флаг
    disable_ollama_thinking: bool = False

    # Сколько раз пытаться перегенерировать, если модель вернула мусор
    max_retries: int = 3

    # Защита от бесконечного цикла, если модель стабильно не возвращает валидный JSON
    max_failed_batches_per_label: int = 10

    # Сколько примеров просить за один запрос
    batch_size: int = 5

    # Печатать сырой ответ модели и детали попыток генерации
    debug: bool = False


ATTRIBUTES = {
    "platform": [
        "Twitter/X",
        "LiveJournal",
        "Lenta.ru comments",
        "VK comments",
        "Telegram comments",
    ],
    "age_demographic": [
        "18-24",
        "25-34",
        "35-44",
        "45-60",
    ],
    "region_context": [
        "Москва",
        "Санкт-Петербург",
        "Новосибирск",
        "Екатеринбург",
        "Казань",
        "Дальний Восток",
        "Юг России",
        "небольшой российский город",
    ],
    "formality": [
        "разговорный",
        "полуформальный",
        "эмоциональный",
        "сдержанный",
        "ироничный",
    ],
    "mention_style": [
        "без упоминаний",
        "одно вымышленное @упоминание",
        "упоминание организации",
    ],
}
