import math

import pytest
from pydantic import ValidationError

from app.schemas.intelligence import RiskLevel
from app.schemas.policy import (
    ConditionField,
    ConditionOperator,
    LogicalOperator,
    Policy,
    PolicyAction,
    PolicyAnalysisInput,
    PolicyCondition,
    PolicyEvaluationRequest,
)
from app.services.policy_engine import (
    PolicyEvaluationEngine,
    evaluate_condition,
    evaluate_policy,
)
from app.services.policy_store import InMemoryPolicyStore


def _eval_request(
    *,
    event_type: str = "order.created",
    payload: dict | None = None,
    risk_score: int | None = None,
    risk_level: RiskLevel | None = None,
) -> PolicyEvaluationRequest:
    analysis = None
    if risk_score is not None or risk_level is not None:
        analysis = PolicyAnalysisInput(risk_score=risk_score, risk_level=risk_level)
    return PolicyEvaluationRequest(
        event_id="evt-pol-1",
        event_type=event_type,
        payload=payload if payload is not None else {},
        analysis=analysis,
    )


@pytest.mark.parametrize(
    ("field", "op", "expected", "request_obj", "should_match"),
    [
        (
            ConditionField.AMOUNT,
            ConditionOperator.GT,
            500_000,
            _eval_request(payload={"amount": 600_000}),
            True,
        ),
        (
            ConditionField.AMOUNT,
            ConditionOperator.GT,
            500_000,
            _eval_request(payload={"amount": 500_000}),
            False,
        ),
        (
            ConditionField.AMOUNT,
            ConditionOperator.LT,
            10_000,
            _eval_request(payload={"amount": 5_000}),
            True,
        ),
        (
            ConditionField.RISK_SCORE,
            ConditionOperator.GTE,
            80,
            _eval_request(risk_score=80),
            True,
        ),
        (
            ConditionField.RISK_SCORE,
            ConditionOperator.LT,
            30,
            _eval_request(risk_score=20),
            True,
        ),
        (
            ConditionField.RISK_LEVEL,
            ConditionOperator.EQ,
            "critical",
            _eval_request(risk_level=RiskLevel.CRITICAL),
            True,
        ),
        (
            ConditionField.PAYMENT_STATUS,
            ConditionOperator.EQ,
            "failed",
            _eval_request(payload={"payment_status": "FAILED"}),
            True,
        ),
        (
            ConditionField.CUSTOMER_AGE_DAYS,
            ConditionOperator.LT,
            7,
            _eval_request(payload={"customer_age_days": 3}),
            True,
        ),
        (
            ConditionField.EVENT_TYPE,
            ConditionOperator.EQ,
            "order.created",
            _eval_request(event_type="order.created"),
            True,
        ),
        (
            ConditionField.PAYMENT_STATUS,
            ConditionOperator.NEQ,
            "failed",
            _eval_request(payload={"payment_status": "paid"}),
            True,
        ),
    ],
)
def test_supported_conditions(
    field: ConditionField,
    op: ConditionOperator,
    expected: int | float | str | bool,
    request_obj: PolicyEvaluationRequest,
    should_match: bool,
) -> None:
    condition = PolicyCondition(field=field, operator=op, value=expected)
    matched, reason = evaluate_condition(condition, request_obj)
    assert matched is should_match
    assert reason


def test_and_and_or_logical_operators() -> None:
    req = _eval_request(payload={"amount": 750_000, "payment_status": "paid"})
    conditions = [
        PolicyCondition(
            field=ConditionField.AMOUNT,
            operator=ConditionOperator.GT,
            value=500_000,
        ),
        PolicyCondition(
            field=ConditionField.PAYMENT_STATUS,
            operator=ConditionOperator.EQ,
            value="failed",
        ),
    ]
    policy_and = Policy(
        id="pol-and",
        name="AND policy",
        description="Both must match.",
        logical_operator=LogicalOperator.AND,
        conditions=conditions,
        action=PolicyAction.REQUIRE_REVIEW,
    )
    policy_or = Policy(
        id="pol-or",
        name="OR policy",
        description="Either may match.",
        logical_operator=LogicalOperator.OR,
        conditions=conditions,
        action=PolicyAction.REQUIRE_REVIEW,
    )
    assert evaluate_policy(policy_and, req).matched is False
    assert evaluate_policy(policy_or, req).matched is True


def test_disabled_policy_does_not_match() -> None:
    policy = Policy(
        id="pol-disabled",
        name="Disabled policy",
        description="Should be skipped.",
        enabled=False,
        conditions=[
            PolicyCondition(
                field=ConditionField.AMOUNT,
                operator=ConditionOperator.GT,
                value=0,
            )
        ],
        action=PolicyAction.ESCALATE,
    )
    detail = evaluate_policy(policy, _eval_request(payload={"amount": 100}))
    assert detail.matched is False
    assert "disabled" in detail.reasons[0].lower()


def test_missing_event_fields_and_invalid_numeric_values_do_not_match() -> None:
    condition = PolicyCondition(
        field=ConditionField.AMOUNT,
        operator=ConditionOperator.GT,
        value=100,
    )
    matched_missing, reason_missing = evaluate_condition(condition, _eval_request())
    assert matched_missing is False
    assert "missing" in reason_missing.lower()

    matched_bool, reason_bool = evaluate_condition(
        condition, _eval_request(payload={"amount": True})
    )
    assert matched_bool is False
    assert "not a valid finite number" in reason_bool.lower()

    matched_str, _ = evaluate_condition(
        condition, _eval_request(payload={"amount": "1000000"})
    )
    assert matched_str is False

    matched_nan, _ = evaluate_condition(
        condition, _eval_request(payload={"amount": math.nan})
    )
    assert matched_nan is False


def test_invalid_operators_and_condition_values_rejected() -> None:
    with pytest.raises(ValidationError):
        PolicyCondition(
            field=ConditionField.AMOUNT,
            operator="eval_expr",  # type: ignore[arg-type]
            value=100,
        )

    with pytest.raises(ValidationError):
        PolicyCondition(
            field=ConditionField.PAYMENT_STATUS,
            operator=ConditionOperator.GT,
            value=10,
        )

    with pytest.raises(ValidationError):
        PolicyCondition(
            field=ConditionField.AMOUNT,
            operator=ConditionOperator.GT,
            value=True,
        )

    with pytest.raises(ValidationError):
        PolicyCondition(
            field=ConditionField.AMOUNT,
            operator=ConditionOperator.GT,
            value=math.inf,
        )


def test_low_risk_cannot_override_critical_risk_even_with_higher_priority() -> None:
    store = InMemoryPolicyStore(
        initial_policies=[
            Policy(
                id="pol-low-high-prio",
                name="Low risk with artificially high priority",
                description="Should never override critical risk review.",
                priority=999,
                conditions=[
                    PolicyCondition(
                        field=ConditionField.AMOUNT,
                        operator=ConditionOperator.LT,
                        value=1_000_000,
                    )
                ],
                action=PolicyAction.ELIGIBLE_FOR_APPROVAL,
            ),
            Policy(
                id="pol-critical-low-prio",
                name="Critical risk review",
                description="Must win due to higher action severity.",
                priority=10,
                conditions=[
                    PolicyCondition(
                        field=ConditionField.RISK_SCORE,
                        operator=ConditionOperator.GTE,
                        value=80,
                    )
                ],
                action=PolicyAction.REQUIRE_REVIEW,
            ),
        ]
    )
    engine = PolicyEvaluationEngine(store)
    result = engine.evaluate(_eval_request(payload={"amount": 25_000}, risk_score=85))
    assert len(result.matched_policies) == 2
    assert result.resulting_action == PolicyAction.REQUIRE_REVIEW
    assert result.winning_policy_id == "pol-critical-low-prio"


def test_priority_breaks_ties_within_same_severity() -> None:
    store = InMemoryPolicyStore(
        initial_policies=[
            Policy(
                id="pol-review-low",
                name="Review low priority",
                description="Lower priority review.",
                priority=50,
                conditions=[
                    PolicyCondition(
                        field=ConditionField.AMOUNT,
                        operator=ConditionOperator.GT,
                        value=100,
                    )
                ],
                action=PolicyAction.REQUIRE_REVIEW,
            ),
            Policy(
                id="pol-review-high",
                name="Review high priority",
                description="Higher priority review.",
                priority=150,
                conditions=[
                    PolicyCondition(
                        field=ConditionField.PAYMENT_STATUS,
                        operator=ConditionOperator.EQ,
                        value="failed",
                    )
                ],
                action=PolicyAction.REQUIRE_REVIEW,
            ),
        ]
    )
    engine = PolicyEvaluationEngine(store)
    result = engine.evaluate(
        _eval_request(payload={"amount": 500, "payment_status": "failed"})
    )
    assert result.winning_policy_id == "pol-review-high"
    assert result.resulting_action == PolicyAction.REQUIRE_REVIEW


def test_multiple_default_policy_matches_and_no_match_defaults_safely() -> None:
    engine = PolicyEvaluationEngine(InMemoryPolicyStore())
    multi = engine.evaluate(
        _eval_request(
            payload={"amount": 850_000, "payment_status": "failed"},
            risk_score=90,
        )
    )
    matched_ids = {p.policy_id for p in multi.matched_policies}
    assert matched_ids == {
        "pol-critical-risk",
        "pol-failed-payment",
        "pol-high-value-tx",
    }
    assert multi.resulting_action == PolicyAction.REQUIRE_REVIEW
    assert multi.winning_policy_id == "pol-critical-risk"

    no_match = engine.evaluate(_eval_request(payload={"amount": 500}))
    assert no_match.matched_policies == []
    assert no_match.resulting_action == PolicyAction.REQUIRE_REVIEW
    assert no_match.winning_policy_id is None
