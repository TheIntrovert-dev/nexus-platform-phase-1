import asyncio

import pytest

from app.exceptions.ai_exceptions import (
    AIAuthenticationError,
    AIInvalidResponseError,
    AIPayloadTooLargeError,
    AIRateLimitError,
    AITimeoutError,
)
from app.schemas.intelligence import (
    AIModelOutput,
    AnalysisRequest,
    EventClassification,
    ExplanationDetail,
    Recommendation,
    RiskLevel,
)
from app.services.intelligence import IntelligenceService


def _request(payload: dict | None = None) -> AnalysisRequest:
    return AnalysisRequest(
        event_id="evt-svc-1",
        event_type="order.created",
        payload=payload if payload is not None else {"amount": 100},
    )


def _valid_model_output() -> AIModelOutput:
    return AIModelOutput(
        classification=EventClassification.ORDER_ACTIVITY,
        risk_level=RiskLevel.LOW,
        risk_score=10,
        confidence_score=0.9,
        recommendation=Recommendation.MONITOR,
        explanation=ExplanationDetail(
            classification="Standard order.",
            risks="No risk flags.",
            recommendation="Continue monitoring.",
            confidence="Sufficient context.",
        ),
        identified_risks=[],
        supporting_evidence=["amount=100"],
    )


class _FlakyProvider:
    name = "flaky"
    model = "flaky-1"

    def __init__(self, outcomes: list):
        self.outcomes = outcomes
        self.calls = 0

    def is_configured(self) -> bool:
        return True

    async def analyze(self, request: AnalysisRequest):
        outcome = self.outcomes[self.calls]
        self.calls += 1
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def test_service_retries_transient_rate_limit_and_succeeds() -> None:
    provider = _FlakyProvider([AIRateLimitError("limit"), _valid_model_output()])
    service = IntelligenceService(
        provider=provider, max_retries=2, retry_backoff_seconds=0.0
    )
    response = asyncio.run(service.analyze(_request()))
    assert provider.calls == 2
    assert response.provider == "flaky"
    assert response.analysis_id
    assert response.processing_time_ms >= 0.0


def test_service_exhausts_retries_on_timeout() -> None:
    provider = _FlakyProvider(
        [AITimeoutError("t1"), AITimeoutError("t2"), AITimeoutError("t3")]
    )
    service = IntelligenceService(
        provider=provider, max_retries=2, retry_backoff_seconds=0.0
    )
    with pytest.raises(AITimeoutError):
        asyncio.run(service.analyze(_request()))
    assert provider.calls == 3


def test_service_does_not_retry_auth_error() -> None:
    provider = _FlakyProvider([AIAuthenticationError("bad key")])
    service = IntelligenceService(
        provider=provider, max_retries=3, retry_backoff_seconds=0.0
    )
    with pytest.raises(AIAuthenticationError):
        asyncio.run(service.analyze(_request()))
    assert provider.calls == 1


def test_service_rejects_invalid_provider_output() -> None:
    provider = _FlakyProvider([{"classification": "not_a_real_class"}])
    service = IntelligenceService(
        provider=provider, max_retries=2, retry_backoff_seconds=0.0
    )
    with pytest.raises(AIInvalidResponseError):
        asyncio.run(service.analyze(_request()))
    assert provider.calls == 1


def test_service_rejects_oversized_payload() -> None:
    provider = _FlakyProvider([_valid_model_output()])
    service = IntelligenceService(provider=provider, max_payload_bytes=256)
    with pytest.raises(AIPayloadTooLargeError):
        asyncio.run(service.analyze(_request(payload={"blob": "x" * 1024})))
    assert provider.calls == 0
