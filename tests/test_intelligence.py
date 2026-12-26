from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_high_value_pending_new_customer_is_referred_for_review() -> None:
    response = client.post(
        "/api/v1/intelligence/analyze",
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
    body = response.json()
    assert body["event_id"] == "evt-001"
    assert body["risk_level"] == "critical"
    assert body["recommendation"] == "escalate"
    assert len(body["identified_risks"]) >= 2


def test_invalid_request_is_rejected() -> None:
    response = client.post(
        "/api/v1/intelligence/analyze",
        json={"event_id": "", "event_type": "order.created", "payload": {}},
    )
    assert response.status_code == 422
