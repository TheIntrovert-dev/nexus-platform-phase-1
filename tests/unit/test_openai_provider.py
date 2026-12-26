import asyncio
import json
from types import SimpleNamespace

import httpx
import openai
import pytest

from app.exceptions.ai_exceptions import (
    AIAuthenticationError,
    AIConfigurationError,
    AIInvalidResponseError,
    AIProviderUnavailableError,
    AIRateLimitError,
    AITimeoutError,
)
from app.schemas.intelligence import (
    AnalysisRequest,
    EventClassification,
    Recommendation,
    RiskLevel,
)
from app.services.providers.openai import OpenAIProvider


def _sample_request() -> AnalysisRequest:
    return AnalysisRequest(
        event_id="evt-oa-1",
        event_type="payment.failed",
        payload={"amount": 200000, "currency": "USD"},
    )


def _valid_json_response() -> str:
    return json.dumps(
        {
            "classification": "payment_issue",
            "risk_level": "medium",
            "risk_score": 55,
            "confidence_score": 0.87,
            "recommendation": "manual_review",
            "explanation": {
                "classification": "Payment failure event.",
                "risks": "Repeated failures may indicate friction or misuse.",
                "recommendation": "Review before retrying settlement.",
                "confidence": "Clear payment_status context.",
            },
            "identified_risks": ["Failed payment event."],
            "supporting_evidence": ["event_type is payment.failed"],
        }
    )


class _FakeCompletions:
    def __init__(self, *, content: str | None = None, error: Exception | None = None):
        self._content = content
        self._error = error

    async def create(self, **kwargs):
        if self._error is not None:
            raise self._error
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=self._content))]
        )


def _make_client(*, content: str | None = None, error: Exception | None = None):
    return SimpleNamespace(
        chat=SimpleNamespace(completions=_FakeCompletions(content=content, error=error))
    )


def _http_response(status_code: int) -> httpx.Response:
    request = httpx.Request("POST", "https://api.openai.com/v1/chat/completions")
    return httpx.Response(status_code=status_code, request=request)


def test_openai_provider_valid_response() -> None:
    client = _make_client(content=_valid_json_response())
    provider = OpenAIProvider(api_key="sk-test", model="gpt-4o-mini", client=client)
    result = asyncio.run(provider.analyze(_sample_request()))
    assert result.classification == EventClassification.PAYMENT_ISSUE
    assert result.risk_level == RiskLevel.MEDIUM
    assert result.risk_score == 55
    assert result.recommendation == Recommendation.MANUAL_REVIEW


def test_openai_provider_missing_api_key_raises_config_error() -> None:
    provider = OpenAIProvider(api_key=None, model="gpt-4o-mini")
    assert provider.is_configured() is False
    with pytest.raises(AIConfigurationError):
        asyncio.run(provider.analyze(_sample_request()))


def test_openai_provider_rejects_non_json_output() -> None:
    client = _make_client(content="not valid json")
    provider = OpenAIProvider(api_key="sk-test", client=client)
    with pytest.raises(AIInvalidResponseError):
        asyncio.run(provider.analyze(_sample_request()))


def test_openai_provider_rejects_empty_output() -> None:
    client = _make_client(content="")
    provider = OpenAIProvider(api_key="sk-test", client=client)
    with pytest.raises(AIInvalidResponseError):
        asyncio.run(provider.analyze(_sample_request()))


def test_openai_provider_rejects_schema_violation() -> None:
    bad = json.loads(_valid_json_response())
    bad["risk_score"] = 999
    client = _make_client(content=json.dumps(bad))
    provider = OpenAIProvider(api_key="sk-test", client=client)
    with pytest.raises(AIInvalidResponseError):
        asyncio.run(provider.analyze(_sample_request()))


def test_openai_provider_maps_auth_error() -> None:
    err = openai.AuthenticationError(
        "invalid key sk-secret",
        response=_http_response(401),
        body=None,
    )
    client = _make_client(error=err)
    provider = OpenAIProvider(api_key="sk-test", client=client)
    with pytest.raises(AIAuthenticationError) as exc_info:
        asyncio.run(provider.analyze(_sample_request()))
    assert exc_info.value.retryable is False
    assert "sk-secret" not in exc_info.value.message


def test_openai_provider_maps_rate_limit_error() -> None:
    err = openai.RateLimitError(
        "rate limit",
        response=_http_response(429),
        body=None,
    )
    client = _make_client(error=err)
    provider = OpenAIProvider(api_key="sk-test", client=client)
    with pytest.raises(AIRateLimitError) as exc_info:
        asyncio.run(provider.analyze(_sample_request()))
    assert exc_info.value.retryable is True


def test_openai_provider_maps_timeout_error() -> None:
    request = httpx.Request("POST", "https://api.openai.com/v1/chat/completions")
    err = openai.APITimeoutError(request=request)
    client = _make_client(error=err)
    provider = OpenAIProvider(api_key="sk-test", client=client)
    with pytest.raises(AITimeoutError) as exc_info:
        asyncio.run(provider.analyze(_sample_request()))
    assert exc_info.value.retryable is True


def test_openai_provider_maps_connection_error() -> None:
    request = httpx.Request("POST", "https://api.openai.com/v1/chat/completions")
    err = openai.APIConnectionError(request=request)
    client = _make_client(error=err)
    provider = OpenAIProvider(api_key="sk-test", client=client)
    with pytest.raises(AIProviderUnavailableError) as exc_info:
        asyncio.run(provider.analyze(_sample_request()))
    assert exc_info.value.retryable is True
