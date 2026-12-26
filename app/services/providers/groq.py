from typing import Any

from app.services.providers.openai import OpenAIProvider

GROQ_BASE_URL = "https://api.groq.com/openai/v1"


class GroqProvider(OpenAIProvider):
    """Groq-backed AIProvider using the official OpenAI SDK compatibility API."""

    name = "groq"

    def __init__(
        self,
        *,
        api_key: str | None,
        model: str = "openai/gpt-oss-120b",
        timeout_seconds: float = 30.0,
        temperature: float = 0.0,
        client: Any | None = None,
    ) -> None:
        super().__init__(
            api_key=api_key,
            model=model,
            timeout_seconds=timeout_seconds,
            temperature=temperature,
            base_url=GROQ_BASE_URL,
            client=client,
        )
