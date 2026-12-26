import asyncio
import json
import logging
import time

from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.exceptions.ai_exceptions import (
    AIConfigurationError,
    AIError,
    AIInvalidResponseError,
    AIPayloadTooLargeError,
)
from app.schemas.intelligence import (
    AIModelOutput,
    AnalysisRequest,
    AnalysisResponse,
    ProviderInfo,
)
from app.services.providers.base import AIProvider
from app.services.providers.groq import GroqProvider
from app.services.providers.mock import MockAIProvider
from app.services.providers.openai import OpenAIProvider

logger = logging.getLogger(__name__)


def build_provider(settings: Settings) -> AIProvider:
    if settings.ai_provider == "mock":
        return MockAIProvider()
    if settings.ai_provider == "openai":
        api_key = (
            settings.openai_api_key.get_secret_value()
            if settings.openai_api_key
            else None
        )
        provider = OpenAIProvider(
            api_key=api_key,
            model=settings.openai_model,
            timeout_seconds=settings.ai_timeout_seconds,
            temperature=settings.ai_temperature,
        )
        if not provider.is_configured():
            raise AIConfigurationError(
                "OPENAI_API_KEY must be set when AI_PROVIDER is 'openai'.",
                provider="openai",
            )
        return provider
    if settings.ai_provider == "groq":
        api_key = (
            settings.groq_api_key.get_secret_value() if settings.groq_api_key else None
        )
        provider = GroqProvider(
            api_key=api_key,
            model=settings.groq_model,
            timeout_seconds=settings.ai_timeout_seconds,
            temperature=settings.ai_temperature,
        )
        if not provider.is_configured():
            raise AIConfigurationError(
                "GROQ_API_KEY must be set when AI_PROVIDER is 'groq'.",
                provider="groq",
            )
        return provider
    raise AIConfigurationError(
        f"Unsupported AI provider: {settings.ai_provider}",
        provider=settings.ai_provider,
    )


def list_provider_info(settings: Settings) -> list[ProviderInfo]:
    openai_configured = bool(
        settings.openai_api_key and settings.openai_api_key.get_secret_value().strip()
    )
    groq_configured = bool(
        settings.groq_api_key and settings.groq_api_key.get_secret_value().strip()
    )
    return [
        ProviderInfo(
            name="mock",
            model=MockAIProvider.model,
            configured=True,
            active=settings.ai_provider == "mock",
            description="Deterministic local substitute for testing and development.",
        ),
        ProviderInfo(
            name="openai",
            model=settings.openai_model,
            configured=openai_configured,
            active=settings.ai_provider == "openai",
            description="OpenAI Chat Completions provider using strict JSON output.",
        ),
        ProviderInfo(
            name="groq",
            model=settings.groq_model,
            configured=groq_configured,
            active=settings.ai_provider == "groq",
            description=(
                "Groq OpenAI-compatible Chat Completions provider using strict "
                "JSON output."
            ),
        ),
    ]


class IntelligenceService:
    """Orchestrates validated event analysis with controlled retry logic."""

    def __init__(
        self,
        provider: AIProvider,
        *,
        max_retries: int = 2,
        max_payload_bytes: int = 16384,
        retry_backoff_seconds: float = 0.25,
    ) -> None:
        self.provider = provider
        self.max_retries = max_retries
        self.max_payload_bytes = max_payload_bytes
        self.retry_backoff_seconds = retry_backoff_seconds

    def _validate_payload_size(self, request: AnalysisRequest) -> None:
        serialized = json.dumps(
            request.payload, ensure_ascii=False, separators=(",", ":")
        ).encode("utf-8")
        if len(serialized) > self.max_payload_bytes:
            raise AIPayloadTooLargeError(
                f"Event payload exceeds maximum allowed size of "
                f"{self.max_payload_bytes} bytes.",
                provider=self.provider.name,
            )

    async def analyze(self, request: AnalysisRequest) -> AnalysisResponse:
        self._validate_payload_size(request)
        started_at = time.perf_counter()

        last_error: AIError | None = None
        for attempt in range(self.max_retries + 1):
            try:
                raw_output = await self.provider.analyze(request)
                validated = AIModelOutput.model_validate(raw_output)
                break
            except ValidationError as exc:
                raise AIInvalidResponseError(
                    "AI provider output failed schema validation.",
                    provider=self.provider.name,
                ) from exc
            except AIError as exc:
                last_error = exc
                should_retry = exc.retryable and attempt < self.max_retries
                logger.warning(
                    "AI analysis attempt %s/%s failed (code=%s, retryable=%s, "
                    "provider=%s, event_id=%s)",
                    attempt + 1,
                    self.max_retries + 1,
                    exc.error_code,
                    exc.retryable,
                    self.provider.name,
                    request.event_id,
                )
                if not should_retry:
                    raise
                await asyncio.sleep(self.retry_backoff_seconds * (2**attempt))
        else:
            assert last_error is not None
            raise last_error

        processing_time_ms = round((time.perf_counter() - started_at) * 1000, 2)
        logger.info(
            "Event analyzed (event_id=%s, event_type=%s, provider=%s, model=%s, "
            "classification=%s, risk_level=%s, risk_score=%s, latency_ms=%s)",
            request.event_id,
            request.event_type,
            self.provider.name,
            self.provider.model,
            validated.classification.value,
            validated.risk_level.value,
            validated.risk_score,
            processing_time_ms,
        )

        return AnalysisResponse(
            event_id=request.event_id,
            event_type=request.event_type,
            classification=validated.classification,
            risk_level=validated.risk_level,
            risk_score=validated.risk_score,
            confidence_score=validated.confidence_score,
            recommendation=validated.recommendation,
            explanation=validated.explanation,
            identified_risks=validated.identified_risks,
            supporting_evidence=validated.supporting_evidence,
            provider=self.provider.name,
            model=self.provider.model,
            processing_time_ms=processing_time_ms,
        )


def get_intelligence_service() -> IntelligenceService:
    settings = get_settings()
    provider = build_provider(settings)
    return IntelligenceService(
        provider=provider,
        max_retries=settings.ai_max_retries,
        max_payload_bytes=settings.ai_max_payload_bytes,
    )
