import os
from abc import ABC, abstractmethod
from typing import Any

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()


def extract_message_text(response: Any) -> str:
    if not response.choices:
        raise ValueError("LLM response has no choices")

    choice = response.choices[0]
    message = choice.message
    content = message.content

    if isinstance(content, str) and content.strip():
        return content.strip()

    if isinstance(content, list):
        text_parts = [
            part.get("text", "")
            for part in content
            if isinstance(part, dict) and part.get("type") == "text"
        ]
        text = "\n".join(part for part in text_parts if part).strip()
        if text:
            return text

    refusal = getattr(message, "refusal", None)
    finish_reason = getattr(choice, "finish_reason", None)
    raise ValueError(
        "LLM response did not contain text content "
        f"(finish_reason={finish_reason!r}, refusal={refusal!r})"
    )


class LLMClient(ABC):
    @abstractmethod
    def generate(
        self,
        prompt: str,
        model: str,
        temperature: float = 0.9,
        max_tokens: int = 350,
    ) -> str:
        pass


class OpenRouterClient(LLMClient):
    def __init__(self, timeout: float = 120.0) -> None:
        api_key = os.getenv("OPENROUTER_API_KEY")
        if not api_key:
            raise ValueError("Не найден OPENROUTER_API_KEY в .env")

        self.client = OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=api_key,
            timeout=timeout,
        )

    def generate(
        self,
        prompt: str,
        model: str,
        temperature: float = 0.9,
        max_tokens: int = 350,
    ) -> str:
        response = self.client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Ты генератор синтетических данных для NLP. "
                        "Возвращай только валидный JSON без markdown."
                    ),
                },
                {
                    "role": "user",
                    "content": prompt,
                },
            ],
            temperature=temperature,
            max_tokens=max_tokens,
        )

        return extract_message_text(response)


class OllamaClient(LLMClient):
    def __init__(
        self,
        timeout: float = 120.0,
        disable_thinking: bool = False,
    ) -> None:
        self.disable_thinking = disable_thinking
        self.client = OpenAI(
            base_url="http://localhost:11434/v1",
            api_key="ollama",
            timeout=timeout,
        )

    def generate(
        self,
        prompt: str,
        model: str,
        temperature: float = 0.9,
        max_tokens: int = 350,
    ) -> str:
        request_params = dict(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Ты генератор синтетических данных для NLP. "
                        "Возвращай только валидный JSON без markdown."
                    ),
                },
                {
                    "role": "user",
                    "content": prompt,
                },
            ],
            temperature=temperature,
            max_tokens=max_tokens,
        )

        if self.disable_thinking:
            request_params["extra_body"] = {"think": False}

        response = self.client.chat.completions.create(**request_params)

        return extract_message_text(response)


def get_client(
    provider: str,
    timeout: float = 120.0,
    disable_ollama_thinking: bool = False,
) -> LLMClient:
    if provider == "openrouter":
        return OpenRouterClient(timeout=timeout)

    if provider == "ollama":
        return OllamaClient(
            timeout=timeout,
            disable_thinking=disable_ollama_thinking,
        )

    raise ValueError(f"Неизвестный provider: {provider}")
