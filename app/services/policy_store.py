from threading import Lock

from app.schemas.policy import (
    ConditionField,
    ConditionOperator,
    LogicalOperator,
    Policy,
    PolicyAction,
    PolicyCondition,
    PolicyCreateRequest,
)


class PolicyAlreadyExistsError(ValueError):
    """Raised when attempting to register a policy with a duplicate ID."""


def build_default_policies() -> list[Policy]:
    """Configurable sample policies for Phase 3.1."""
    return [
        Policy(
            id="pol-critical-risk",
            name="Critical risk transaction review",
            description="Requires review when AI risk_score is 80 or above.",
            event_type="*",
            enabled=True,
            priority=120,
            logical_operator=LogicalOperator.AND,
            conditions=[
                PolicyCondition(
                    field=ConditionField.RISK_SCORE,
                    operator=ConditionOperator.GTE,
                    value=80,
                )
            ],
            action=PolicyAction.REQUIRE_REVIEW,
        ),
        Policy(
            id="pol-failed-payment",
            name="Failed payment review",
            description="Requires review when payment_status equals 'failed'.",
            event_type="*",
            enabled=True,
            priority=110,
            logical_operator=LogicalOperator.AND,
            conditions=[
                PolicyCondition(
                    field=ConditionField.PAYMENT_STATUS,
                    operator=ConditionOperator.EQ,
                    value="failed",
                )
            ],
            action=PolicyAction.REQUIRE_REVIEW,
        ),
        Policy(
            id="pol-high-value-tx",
            name="High-value transaction review",
            description="Requires review when transaction amount exceeds 500,000 NGN.",
            event_type="*",
            enabled=True,
            priority=100,
            logical_operator=LogicalOperator.AND,
            conditions=[
                PolicyCondition(
                    field=ConditionField.AMOUNT,
                    operator=ConditionOperator.GT,
                    value=500_000,
                )
            ],
            action=PolicyAction.REQUIRE_REVIEW,
        ),
        Policy(
            id="pol-low-risk-tx",
            name="Low-risk transaction eligibility",
            description=(
                "Marks events with risk_score below 30 as eligible for approval "
                "(cannot override higher-severity policies)."
            ),
            event_type="*",
            enabled=True,
            priority=10,
            logical_operator=LogicalOperator.AND,
            conditions=[
                PolicyCondition(
                    field=ConditionField.RISK_SCORE,
                    operator=ConditionOperator.LT,
                    value=30,
                )
            ],
            action=PolicyAction.ELIGIBLE_FOR_APPROVAL,
        ),
    ]


class InMemoryPolicyStore:
    """Thread-safe in-memory policy store for Phase 3.1."""

    def __init__(self, initial_policies: list[Policy] | None = None) -> None:
        self._lock = Lock()
        seed = (
            initial_policies
            if initial_policies is not None
            else build_default_policies()
        )
        self._policies: dict[str, Policy] = {policy.id: policy for policy in seed}

    def list_policies(self) -> list[Policy]:
        with self._lock:
            return sorted(
                self._policies.values(),
                key=lambda p: (-p.priority, p.id),
            )

    def get_policy(self, policy_id: str) -> Policy | None:
        with self._lock:
            return self._policies.get(policy_id)

    def create_policy(self, request: PolicyCreateRequest) -> Policy:
        payload = request.model_dump(exclude={"id"}, exclude_none=True)
        policy = Policy(**payload, **({"id": request.id} if request.id else {}))
        with self._lock:
            if policy.id in self._policies:
                raise PolicyAlreadyExistsError(
                    f"Policy with id '{policy.id}' already exists."
                )
            self._policies[policy.id] = policy
        return policy


_default_store = InMemoryPolicyStore()


def get_policy_store() -> InMemoryPolicyStore:
    return _default_store
