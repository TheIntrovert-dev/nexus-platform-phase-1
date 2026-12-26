from math import isfinite
from typing import Any

from app.schemas.policy import (
    ACTION_SEVERITY,
    ConditionField,
    ConditionOperator,
    EvaluatedPolicyDetail,
    LogicalOperator,
    Policy,
    PolicyAction,
    PolicyCondition,
    PolicyEvaluationRequest,
    PolicyEvaluationResult,
)
from app.services.policy_store import InMemoryPolicyStore


def _is_valid_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and isfinite(value)
    )


def _extract_field_value(
    field: ConditionField, request: PolicyEvaluationRequest
) -> Any:
    if field == ConditionField.EVENT_TYPE:
        return request.event_type
    if field in (ConditionField.RISK_SCORE, ConditionField.RISK_LEVEL):
        if request.analysis is None:
            return None
        raw = getattr(request.analysis, field.value)
        if raw is None:
            return None
        return raw.value if hasattr(raw, "value") else raw
    return request.payload.get(field.value)


def evaluate_condition(
    condition: PolicyCondition, request: PolicyEvaluationRequest
) -> tuple[bool, str]:
    """Deterministically evaluate one condition with no dynamic code execution."""
    actual = _extract_field_value(condition.field, request)
    field_name = condition.field.value
    op = condition.operator
    expected = condition.value

    if actual is None:
        return False, f"Field '{field_name}' is missing."

    if op in (
        ConditionOperator.GT,
        ConditionOperator.GTE,
        ConditionOperator.LT,
        ConditionOperator.LTE,
    ):
        if not _is_valid_number(actual):
            return False, f"Field '{field_name}' is not a valid finite number."
        if op == ConditionOperator.GT:
            matched = actual > expected
        elif op == ConditionOperator.GTE:
            matched = actual >= expected
        elif op == ConditionOperator.LT:
            matched = actual < expected
        else:
            matched = actual <= expected
        outcome = "matched" if matched else "did not match"
        return matched, f"{field_name} ({actual}) {op.value} {expected} {outcome}."

    if isinstance(actual, str) and isinstance(expected, str):
        lhs: Any = actual.lower()
        rhs: Any = expected.lower()
    elif isinstance(actual, bool) != isinstance(expected, bool):
        lhs, rhs = object(), object()
    else:
        lhs, rhs = actual, expected

    if op == ConditionOperator.EQ:
        matched = lhs == rhs
    else:
        matched = lhs != rhs

    outcome = "matched" if matched else "did not match"
    return matched, f"{field_name} ({actual}) {op.value} {expected} {outcome}."


def _policy_applies_to_event(policy: Policy, event_type: str) -> bool:
    return policy.event_type == "*" or policy.event_type.lower() == event_type.lower()


def evaluate_policy(
    policy: Policy, request: PolicyEvaluationRequest
) -> EvaluatedPolicyDetail:
    if not policy.enabled:
        return EvaluatedPolicyDetail(
            policy_id=policy.id,
            name=policy.name,
            priority=policy.priority,
            action=policy.action,
            matched=False,
            reasons=["Policy is disabled."],
        )

    if not _policy_applies_to_event(policy, request.event_type):
        return EvaluatedPolicyDetail(
            policy_id=policy.id,
            name=policy.name,
            priority=policy.priority,
            action=policy.action,
            matched=False,
            reasons=[
                f"Policy applies to event_type '{policy.event_type}', "
                f"not '{request.event_type}'."
            ],
        )

    results = [evaluate_condition(cond, request) for cond in policy.conditions]
    reasons = [reason for _, reason in results]

    if policy.logical_operator == LogicalOperator.AND:
        matched = all(is_match for is_match, _ in results)
    else:
        matched = any(is_match for is_match, _ in results)

    return EvaluatedPolicyDetail(
        policy_id=policy.id,
        name=policy.name,
        priority=policy.priority,
        action=policy.action,
        matched=matched,
        reasons=reasons,
    )


class PolicyEvaluationEngine:
    """Deterministic business policy evaluator. Never executes actions."""

    def __init__(self, store: InMemoryPolicyStore) -> None:
        self.store = store

    def evaluate(self, request: PolicyEvaluationRequest) -> PolicyEvaluationResult:
        policies = self.store.list_policies()
        matched: list[EvaluatedPolicyDetail] = []
        unmatched: list[EvaluatedPolicyDetail] = []

        for policy in policies:
            detail = evaluate_policy(policy, request)
            if detail.matched:
                matched.append(detail)
            else:
                unmatched.append(detail)

        if not matched:
            return PolicyEvaluationResult(
                event_id=request.event_id,
                event_type=request.event_type,
                matched_policies=[],
                unmatched_policies=unmatched,
                resulting_action=PolicyAction.REQUIRE_REVIEW,
                winning_policy_id=None,
                reasons=[
                    "No policies matched this event; defaulting safely to "
                    "REQUIRE_REVIEW (actions are never auto-executed)."
                ],
            )

        # Deterministic conflict resolution:
        # 1. Highest action severity wins (prevents low-risk overriding critical-risk).
        # 2. Highest explicit priority breaks ties.
        # 3. Lexicographically largest policy_id breaks remaining ties.
        winner = max(
            matched,
            key=lambda detail: (
                ACTION_SEVERITY[detail.action],
                detail.priority,
                detail.policy_id,
            ),
        )

        reasons = [
            f"Winning policy '{winner.name}' ({winner.policy_id}) selected "
            f"action '{winner.action.value}' "
            f"(severity={ACTION_SEVERITY[winner.action]}, priority={winner.priority})."
        ]
        if len(matched) > 1:
            others = ", ".join(
                p.policy_id for p in matched if p.policy_id != winner.policy_id
            )
            reasons.append(f"Other matched policies considered: {others}.")
        reasons.extend(winner.reasons)

        return PolicyEvaluationResult(
            event_id=request.event_id,
            event_type=request.event_type,
            matched_policies=matched,
            unmatched_policies=unmatched,
            resulting_action=winner.action,
            winning_policy_id=winner.policy_id,
            reasons=reasons,
        )
