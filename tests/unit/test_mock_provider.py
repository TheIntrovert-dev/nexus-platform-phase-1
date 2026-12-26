import asyncio

from app.schemas.intelligence import (
    AnalysisRequest,
    EventClassification,
    Recommendation,
    RiskLevel,
)
from app.services.providers.mock import MockAIProvider


def test_mock_provider_high_value_new_customer_order() -> None:
    provider = MockAIProvider()
    req = AnalysisRequest(
        event_id="evt-001",
        event_type="order.created",
        payload={
            "amount": 850000,
            "currency": "NGN",
            "payment_status": "pending",
            "customer_age_days": 2,
        },
    )
    result = asyncio.run(provider.analyze(req))
    assert result.classification == EventClassification.ORDER_ACTIVITY
    assert result.risk_level == RiskLevel.CRITICAL
    assert result.risk_score >= 80
    assert result.recommendation == Recommendation.ESCALATE
    assert len(result.identified_risks) >= 2
    assert len(result.supporting_evidence) >= 2


def test_mock_provider_low_risk_event() -> None:
    provider = MockAIProvider()
    req = AnalysisRequest(
        event_id="evt-002",
        event_type="customer.profile_updated",
        payload={"customer_age_days": 120},
    )
    result = asyncio.run(provider.analyze(req))
    assert result.classification == EventClassification.CUSTOMER_ACTIVITY
    assert result.risk_level == RiskLevel.LOW
    assert result.recommendation == Recommendation.MONITOR
    assert result.identified_risks == []


def test_mock_provider_failed_payment_and_boolean_guard() -> None:
    provider = MockAIProvider()
    req = AnalysisRequest(
        event_id="evt-003",
        event_type="order.updated",
        payload={
            "amount": True,
            "customer_age_days": False,
            "payment_status": "failed",
        },
    )
    result = asyncio.run(provider.analyze(req))
    assert result.classification == EventClassification.PAYMENT_ISSUE
    assert result.risk_score == 40
    assert result.risk_level == RiskLevel.MEDIUM


def test_mock_provider_unknown_event_type() -> None:
    provider = MockAIProvider()
    req = AnalysisRequest(
        event_id="evt-004",
        event_type="custom.something",
        payload={},
    )
    result = asyncio.run(provider.analyze(req))
    assert result.classification == EventClassification.UNKNOWN
