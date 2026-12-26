from fastapi.testclient import TestClient

from app.exceptions.ai_exceptions import (
    AIAuthenticationError,
    AIPayloadTooLargeError,
    AIRateLimitError,
    AITimeoutError,
)
from app.main import app
from app.services.intelligence import get_intelligence_service


class _FailingService:
    def __init__(self, exc: Exception) -> None:
        self._exc = exc

    async def analyze(self, request):
        raise self._exc


def test_analyze_endpoint_returns_full_phase2_schema() -> None:
    client = TestClient(app)
    response = client.post(
        "/api/v1/intelligence/analyze",
        headers={"X-Request-ID": "req-test-123"},
        json={
            "event_id": "evt-001",
            "event_type": "order.created",
            "payload": {
                "amount": 850000,
                "currency": "NGN",
                "payment_status": "pending",
                "customer_age_days": 2,
            },
        },
    )
    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "req-test-123"
    body = response.json()
    for field in (
        "analysis_id",
        "event_id",
        "event_type",
        "classification",
        "risk_level",
        "risk_score",
        "confidence_score",
        "recommendation",
        "explanation",
        "identified_risks",
        "supporting_evidence",
        "provider",
        "model",
        "processing_time_ms",
        "created_at",
    ):
        assert field in body
    assert body["event_id"] == "evt-001"
    assert body["classification"] == "order_activity"
    assert body["risk_level"] == "critical"
    assert 0 <= body["risk_score"] <= 100
    assert 0.0 <= body["confidence_score"] <= 1.0
    assert body["provider"] == "mock"


def test_analyze_endpoint_rejects_invalid_and_extra_fields() -> None:
    client = TestClient(app)
    resp_blank = client.post(
        "/api/v1/intelligence/analyze",
        json={"event_id": "   ", "event_type": "order.created", "payload": {}},
    )
    assert resp_blank.status_code == 422

    resp_extra = client.post(
        "/api/v1/intelligence/analyze",
        json={
            "event_id": "evt-1",
            "event_type": "order.created",
            "payload": {},
            "extra": "nope",
        },
    )
    assert resp_extra.status_code == 422


def test_intelligence_health_and_providers_endpoints() -> None:
    client = TestClient(app)
    health_resp = client.get("/api/v1/intelligence/health")
    assert health_resp.status_code == 200
    health_body = health_resp.json()
    assert health_body["status"] == "healthy"
    assert health_body["provider"] == "mock"
    assert health_body["configured"] is True

    providers_resp = client.get("/api/v1/intelligence/providers")
    assert providers_resp.status_code == 200
    providers_body = providers_resp.json()
    assert providers_body["active_provider"] == "mock"
    names = {item["name"] for item in providers_body["providers"]}
    assert {"mock", "openai", "groq"}.issubset(names)


def test_analyze_error_responses_use_safe_envelope() -> None:
    cases = [
        (AITimeoutError("AI provider request timed out."), 504, "ai_timeout_error"),
        (
            AIRateLimitError("AI provider rate limit exceeded."),
            429,
            "ai_rate_limit_error",
        ),
        (
            AIAuthenticationError("AI provider authentication failed."),
            502,
            "ai_authentication_error",
        ),
        (
            AIPayloadTooLargeError("Payload too large."),
            413,
            "ai_payload_too_large",
        ),
    ]
    client = TestClient(app)
    for exc, expected_status, expected_code in cases:
        app.dependency_overrides[get_intelligence_service] = lambda e=exc: (
            _FailingService(e)
        )
        try:
            response = client.post(
                "/api/v1/intelligence/analyze",
                json={
                    "event_id": "evt-err",
                    "event_type": "order.created",
                    "payload": {},
                },
            )
            assert response.status_code == expected_status
            body = response.json()
            assert body["error_code"] == expected_code
            assert "request_id" in body
            assert "sk-" not in body["message"]
        finally:
            app.dependency_overrides.clear()
