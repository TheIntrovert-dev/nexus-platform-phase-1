from datetime import UTC, datetime
from enum import StrEnum
from math import isfinite
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.intelligence import RiskLevel


class PolicyAction(StrEnum):
    """Deterministic advisory/authorization gate outcomes (never auto-executed)."""

    ELIGIBLE_FOR_APPROVAL = "ELIGIBLE_FOR_APPROVAL"
    HOLD = "HOLD"
    REQUIRE_REVIEW = "REQUIRE_REVIEW"
    ESCALATE = "ESCALATE"
    DENY_RECOMMENDATION = "DENY_RECOMMENDATION"


ACTION_SEVERITY: dict[PolicyAction, int] = {
    PolicyAction.ELIGIBLE_FOR_APPROVAL: 1,
    PolicyAction.HOLD: 2,
    PolicyAction.REQUIRE_REVIEW: 3,
    PolicyAction.ESCALATE: 4,
    PolicyAction.DENY_RECOMMENDATION: 5,
}


class ConditionField(StrEnum):
    AMOUNT = "amount"
    RISK_SCORE = "risk_score"
    RISK_LEVEL = "risk_level"
    PAYMENT_STATUS = "payment_status"
    CUSTOMER_AGE_DAYS = "customer_age_days"
    EVENT_TYPE = "event_type"


NUMERIC_FIELDS: frozenset[ConditionField] = frozenset(
    {
        ConditionField.AMOUNT,
        ConditionField.RISK_SCORE,
        ConditionField.CUSTOMER_AGE_DAYS,
    }
)


class ConditionOperator(StrEnum):
    GT = "gt"
    GTE = "gte"
    LT = "lt"
    LTE = "lte"
    EQ = "eq"
    NEQ = "neq"


NUMERIC_OPERATORS: frozenset[ConditionOperator] = frozenset(
    {
        ConditionOperator.GT,
        ConditionOperator.GTE,
        ConditionOperator.LT,
        ConditionOperator.LTE,
    }
)


class LogicalOperator(StrEnum):
    AND = "AND"
    OR = "OR"


def _is_finite_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and isfinite(value)
    )


class PolicyCondition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    field: ConditionField
    operator: ConditionOperator
    value: int | float | str | bool

    @model_validator(mode="after")
    def validate_field_and_operator(self) -> "PolicyCondition":
        if self.operator in NUMERIC_OPERATORS:
            if self.field not in NUMERIC_FIELDS:
                raise ValueError(
                    f"Operator '{self.operator.value}' is only valid for numeric "
                    f"fields, not '{self.field.value}'."
                )
            if not _is_finite_number(self.value):
                raise ValueError(
                    f"Operator '{self.operator.value}' requires a finite numeric value."
                )
        elif isinstance(self.value, float) and not isfinite(self.value):
            raise ValueError("Numeric condition values must be finite.")
        return self


class PolicyBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=160)
    description: str = Field(min_length=1, max_length=600)
    event_type: str = Field(default="*", min_length=1, max_length=128)
    enabled: bool = True
    priority: int = Field(default=50, ge=0, le=1000)
    logical_operator: LogicalOperator = LogicalOperator.AND
    conditions: list[PolicyCondition] = Field(min_length=1, max_length=25)
    action: PolicyAction

    @field_validator("name", "description", "event_type")
    @classmethod
    def reject_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field must not be blank.")
        return cleaned


class PolicyCreateRequest(PolicyBase):
    id: str | None = Field(default=None, min_length=1, max_length=128)

    @field_validator("id")
    @classmethod
    def validate_id(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Policy id must not be blank.")
        return cleaned


class Policy(PolicyBase):
    id: str = Field(default_factory=lambda: f"pol-{uuid4().hex[:12]}")
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class PolicyAnalysisInput(BaseModel):
    """Strictly validated subset of AI intelligence output used for evaluation."""

    model_config = ConfigDict(extra="ignore")

    risk_score: int | None = Field(default=None, ge=0, le=100)
    risk_level: RiskLevel | None = None
    confidence_score: float | None = Field(default=None, ge=0.0, le=1.0)
    recommendation: str | None = Field(default=None, max_length=64)


class PolicyEvaluationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: str = Field(min_length=1, max_length=128)
    event_type: str = Field(min_length=1, max_length=128)
    payload: dict[str, Any] = Field(default_factory=dict)
    analysis: PolicyAnalysisInput | None = None

    @field_validator("event_id", "event_type")
    @classmethod
    def reject_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field must not be blank.")
        return cleaned


class EvaluatedPolicyDetail(BaseModel):
    policy_id: str
    name: str
    priority: int
    action: PolicyAction
    matched: bool
    reasons: list[str]


class PolicyEvaluationResult(BaseModel):
    evaluation_id: str = Field(default_factory=lambda: str(uuid4()))
    event_id: str
    event_type: str
    matched_policies: list[EvaluatedPolicyDetail]
    unmatched_policies: list[EvaluatedPolicyDetail]
    resulting_action: PolicyAction
    winning_policy_id: str | None = None
    reasons: list[str]
    evaluated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
