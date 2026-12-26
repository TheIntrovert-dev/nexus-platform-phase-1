from fastapi.testclient import TestClient

from app.main import app
from app.services.policy_store import InMemoryPolicyStore, get_policy_store


def _make_client() -> tuple[TestClient, InMemoryPolicyStore]:
    store = InMemoryPolicyStore()
    app.dependency_overrides[get_policy_store] = lambda: store
    return TestClient(app), store


def test_list_and_get_default_policies() -> None:
    client, _ = _make_client()
    try:
        resp = client.get("/api/v1/policies")
        assert resp.status_code == 200
        policies = resp.json()
        ids = {p["id"] for p in policies}
        assert {
            "pol-high-value-tx",
            "pol-critical-risk",
            "pol-failed-payment",
            "pol-low-risk-tx",
        }.issubset(ids)

        detail_resp = client.get("/api/v1/policies/pol-high-value-tx")
        assert detail_resp.status_code == 200
        assert detail_resp.json()["action"] == "REQUIRE_REVIEW"

        missing_resp = client.get("/api/v1/policies/does-not-exist")
        assert missing_resp.status_code == 404
    finally:
        app.dependency_overrides.clear()


def test_create_policy_and_evaluate() -> None:
    client, _ = _make_client()
    try:
        create_payload = {
            "id": "pol-new-customer-large-order",
            "name": "New customer large order escalation",
            "description": "Escalate large orders for accounts under 7 days old.",
            "event_type": "order.created",
            "enabled": True,
            "priority": 200,
            "logical_operator": "AND",
            "conditions": [
                {"field": "amount", "operator": "gt", "value": 250000},
                {"field": "customer_age_days", "operator": "lt", "value": 7},
            ],
            "action": "ESCALATE",
        }
        create_resp = client.post("/api/v1/policies", json=create_payload)
        assert create_resp.status_code == 201
        created = create_resp.json()
        assert created["id"] == "pol-new-customer-large-order"
        assert "created_at" in created

        dup_resp = client.post("/api/v1/policies", json=create_payload)
        assert dup_resp.status_code == 409

        eval_resp = client.post(
            "/api/v1/policies/evaluate",
            json={
                "event_id": "evt-eval-1",
                "event_type": "order.created",
                "payload": {
                    "amount": 600000,
                    "payment_status": "pending",
                    "customer_age_days": 2,
                },
                "analysis": {"risk_score": 82, "risk_level": "critical"},
            },
        )
        assert eval_resp.status_code == 200
        body = eval_resp.json()
        assert body["resulting_action"] == "ESCALATE"
        assert body["winning_policy_id"] == "pol-new-customer-large-order"
        assert "evaluation_id" in body
        assert "evaluated_at" in body
        assert len(body["matched_policies"]) >= 2
        assert body["reasons"]
    finally:
        app.dependency_overrides.clear()


def test_evaluate_low_risk_event_returns_eligible_for_approval() -> None:
    client, _ = _make_client()
    try:
        eval_resp = client.post(
            "/api/v1/policies/evaluate",
            json={
                "event_id": "evt-low-1",
                "event_type": "order.created",
                "payload": {"amount": 15000, "payment_status": "paid"},
                "analysis": {"risk_score": 12, "risk_level": "low"},
            },
        )
        assert eval_resp.status_code == 200
        body = eval_resp.json()
        assert body["resulting_action"] == "ELIGIBLE_FOR_APPROVAL"
        assert body["winning_policy_id"] == "pol-low-risk-tx"
    finally:
        app.dependency_overrides.clear()


def test_create_policy_rejects_invalid_operator() -> None:
    client, _ = _make_client()
    try:
        bad_resp = client.post(
            "/api/v1/policies",
            json={
                "name": "Bad policy",
                "description": "Invalid operator.",
                "conditions": [{"field": "amount", "operator": "exec", "value": 100}],
                "action": "REQUIRE_REVIEW",
            },
        )
        assert bad_resp.status_code == 422
    finally:
        app.dependency_overrides.clear()
