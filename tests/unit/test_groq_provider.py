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
from app.services.providers.groq import GROQ_BASE_URL, GroqProvider


def _sample_request() -> AnalysisRequest:
    return AnalysisRequest(
        event_id="evt-groq-1",
        event_type="order.created",
        payload={"amount": 750000, "currency": "NGN", "payment_status": "pending"},
    )


def _valid_json_response() -> str:
    return json.dumps(
        {
            "classification": "order_activity",
            "risk_level": "high",
            "risk_score": 74,
            "confidence_score": 0.85,
            "recommendation": "manual_review",
            "explanation": {
                "classification": "Order creation event.",
                "risks": "High amount with pending payment.",
                "recommendation": "Route to manual review.",
                "confidence": "Primary order attributes are present.",
            },
            "identified_risks": ["High-value order", "Pending payment"],
            "supporting_evidence": ["amount=750000", "payment_status=pending"],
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
    request = httpx.Request("POST", f"{GROQ_BASE_URL}/chat/completions")
    return httpx.Response(status_code=status_code, request=request)


def test_groq_provider_defaults_and_valid_response() -> None:
    client = _make_client(content=_valid_json_response())
    provider = GroqProvider(api_key="gsk-test", client=client)
    assert provider.name == "groq"
    assert provider.base_url == GROQ_BASE_URL
    result = asyncio.run(provider.analyze(_sample_request()))
    assert result.classification == EventClassification.ORDER_ACTIVITY
    assert result.risk_level == RiskLevel.HIGH
    assert result.risk_score == 74
    assert result.recommendation == Recommendation.MANUAL_REVIEW


def test_groq_provider_missing_api_key_raises_config_error() -> None:
    provider = GroqProvider(api_key=None)
    assert provider.is_configured() is False
    with pytest.raises(AIConfigurationError) as exc_info:
        asyncio.run(provider.analyze(_sample_request()))
    assert exc_info.value.provider == "groq"


def test_groq_provider_rejects_malformed_json_and_schema_violations() -> None:
    provider_bad_json = GroqProvider(
        api_key="gsk-test",
        client=_make_client(content="not-json"),
    )
    with pytest.raises(AIInvalidResponseError):
        asyncio.run(provider_bad_json.analyze(_sample_request()))

    bad = json.loads(_valid_json_response())
    bad["confidence_score"] = 2.0
    provider_bad_schema = GroqProvider(
        api_key="gsk-test",
        client=_make_client(content=json.dumps(bad)),
    )
    with pytest.raises(AIInvalidResponseError):
        asyncio.run(provider_bad_schema.analyze(_sample_request()))


def test_groq_provider_maps_auth_rate_limit_timeout_and_connection_errors() -> None:
    auth_err = openai.AuthenticationError(
        "bad key gsk-should-not-leak",
        response=_http_response(401),
        body=None,
    )
    auth_provider = GroqProvider(
        api_key="gsk-test", client=_make_client(error=auth_err)
    )
    with pytest.raises(AIAuthenticationError) as auth_exc:
        asyncio.run(auth_provider.analyze(_sample_request()))
    assert auth_exc.value.retryable is False
    assert auth_exc.value.provider == "groq"
    assert "gsk-should-not-leak" not in auth_exc.value.message

    rl_err = openai.RateLimitError(
        "rate limit",
        response=_http_response(429),
        body=None,
    )
    rl_provider = GroqProvider(api_key="gsk-test", client=_make_client(error=rl_err))
    with pytest.raises(AIRateLimitError) as rl_exc:
        asyncio.run(rl_provider.analyze(_sample_request()))
    assert rl_exc.value.retryable is True

    req = httpx.Request("POST", f"{GROQ_BASE_URL}/chat/completions")
    timeout_provider = GroqProvider(
        api_key="gsk-test",
        client=_make_client(error=openai.APITimeoutError(request=req)),
    )
    with pytest.raises(AITimeoutError) as timeout_exc:
        asyncio.run(timeout_provider.analyze(_sample_request()))
    assert timeout_exc.value.retryable is True

    conn_provider = GroqProvider(
        api_key="gsk-test",
        client=_make_client(error=openai.APIConnectionError(request=req)),
    )
    with pytest.raises(AIProviderUnavailableError) as conn_exc:
        asyncio.run(conn_provider.analyze(_sample_request()))
    assert conn_exc.value.retryable is True
