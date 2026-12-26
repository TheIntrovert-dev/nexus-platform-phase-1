import json
from typing import Any

import openai
from pydantic import ValidationError

from app.exceptions.ai_exceptions import (
    AIAuthenticationError,
    AIConfigurationError,
    AIError,
    AIInvalidResponseError,
    AIProviderUnavailableError,
    AIRateLimitError,
    AITimeoutError,
)
from app.schemas.intelligence import AIModelOutput, AnalysisRequest
from app.services.prompts.intelligence import SYSTEM_PROMPT, build_analysis_user_prompt


class OpenAIProvider:
    """OpenAI-backed AIProvider using the official AsyncOpenAI SDK."""

    name = "openai"

    def __init__(
        self,
        *,
        api_key: str | None,
        model: str = "gpt-4o-mini",
        timeout_seconds: float = 30.0,
        temperature: float = 0.0,
        base_url: str | None = None,
        client: Any | None = None,
    ) -> None:
        self._api_key = api_key.strip() if api_key else ""
        self.model = model
        self.timeout_seconds = timeout_seconds
        self.temperature = temperature
        self.base_url = base_url
        self._client = client

    def is_configured(self) -> bool:
        return bool(self._api_key) or self._client is not None

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client
        if not self._api_key:
            raise AIConfigurationError(
                f"{self.name} provider is not configured: missing API key.",
                provider=self.name,
            )
        # Disable SDK-level retries so IntelligenceService controls retry policy.
        client_kwargs: dict[str, Any] = {
            "api_key": self._api_key,
            "timeout": self.timeout_seconds,
            "max_retries": 0,
        }
        if self.base_url:
            client_kwargs["base_url"] = self.base_url
        self._client = openai.AsyncOpenAI(**client_kwargs)
        return self._client

    async def analyze(self, request: AnalysisRequest) -> AIModelOutput:
        client = self._get_client()
        user_prompt = build_analysis_user_prompt(request)

        try:
            completion = await client.chat.completions.create(
                model=self.model,
                temperature=self.temperature,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                timeout=self.timeout_seconds,
            )
        except openai.AuthenticationError as exc:
            raise AIAuthenticationError(
                "AI provider authentication failed.",
                provider=self.name,
            ) from exc
        except openai.RateLimitError as exc:
            raise AIRateLimitError(
                "AI provider rate limit exceeded.",
                provider=self.name,
            ) from exc
        except (openai.APITimeoutError, TimeoutError) as exc:
            raise AITimeoutError(
                "AI provider request timed out.",
                provider=self.name,
            ) from exc
        except (openai.APIConnectionError, openai.InternalServerError) as exc:
            raise AIProviderUnavailableError(
                "AI provider is temporarily unavailable.",
                provider=self.name,
            ) from exc
        except openai.APIStatusError as exc:
            raise AIError(
                f"AI provider returned an unexpected error (status {exc.status_code}).",
                provider=self.name,
            ) from exc

        try:
            content = completion.choices[0].message.content
        except (AttributeError, IndexError, TypeError) as exc:
            raise AIInvalidResponseError(
                "AI provider returned an empty or malformed response envelope.",
                provider=self.name,
            ) from exc

        if not isinstance(content, str) or not content.strip():
            raise AIInvalidResponseError(
                "AI provider returned empty content.",
                provider=self.name,
            )

        try:
            raw_data = json.loads(content)
        except json.JSONDecodeError as exc:
            raise AIInvalidResponseError(
                "AI provider returned non-JSON content.",
                provider=self.name,
            ) from exc

        if not isinstance(raw_data, dict):
            raise AIInvalidResponseError(
                "AI provider JSON response must be an object.",
                provider=self.name,
            )

        try:
            return AIModelOutput.model_validate(raw_data)
        except ValidationError as exc:
            raise AIInvalidResponseError(
                "AI provider response failed strict schema validation.",
                provider=self.name,
            ) from exc
