from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator


class EventClassification(StrEnum):
    FINANCIAL_ACTIVITY = "financial_activity"
    CUSTOMER_ACTIVITY = "customer_activity"
    OPERATIONAL_ISSUE = "operational_issue"
    SECURITY_EVENT = "security_event"
    ORDER_ACTIVITY = "order_activity"
    PAYMENT_ISSUE = "payment_issue"
    SYSTEM_EVENT = "system_event"
    UNKNOWN = "unknown"


class RiskLevel(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Recommendation(StrEnum):
    APPROVE_FOR_REVIEW = "approve_for_review"
    MANUAL_REVIEW = "manual_review"
    REQUEST_MORE_INFORMATION = "request_more_information"
    ESCALATE = "escalate"
    MONITOR = "monitor"
    REJECT_RECOMMENDATION = "reject_recommendation"


class ExplanationDetail(BaseModel):
    """Concise, evidence-based explanations without hidden chain-of-thought."""

    model_config = ConfigDict(extra="forbid")

    classification: str = Field(min_length=1, max_length=600)
    risks: str = Field(min_length=1, max_length=800)
    recommendation: str = Field(min_length=1, max_length=600)
    confidence: str = Field(min_length=1, max_length=500)


class AnalysisRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: str = Field(min_length=1, max_length=128)
    event_type: str = Field(min_length=1, max_length=128)
    payload: dict[str, Any]

    @field_validator("event_id", "event_type")
    @classmethod
    def strip_and_reject_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field must not be blank.")
        return cleaned


class AIModelOutput(BaseModel):
    """Strict contract validated against raw untrusted AI provider output."""

    model_config = ConfigDict(extra="forbid")

    classification: EventClassification
    risk_level: RiskLevel
    risk_score: int = Field(ge=0, le=100)
    confidence_score: float = Field(ge=0.0, le=1.0)
    recommendation: Recommendation
    explanation: ExplanationDetail
    identified_risks: list[str] = Field(default_factory=list, max_length=20)
    supporting_evidence: list[str] = Field(default_factory=list, max_length=20)

    @field_validator("identified_risks", "supporting_evidence")
    @classmethod
    def validate_items(cls, items: list[str]) -> list[str]:
        cleaned: list[str] = []
        for item in items:
            text = item.strip()
            if not text:
                raise ValueError("List entries must not be blank.")
            if len(text) > 400:
                raise ValueError("List entries must be at most 400 characters.")
            cleaned.append(text)
        return cleaned


class AnalysisResponse(BaseModel):
    analysis_id: str = Field(default_factory=lambda: str(uuid4()))
    event_id: str
    event_type: str
    classification: EventClassification
    risk_level: RiskLevel
    risk_score: int = Field(ge=0, le=100)
    confidence_score: float = Field(ge=0.0, le=1.0)
    recommendation: Recommendation
    explanation: ExplanationDetail
    identified_risks: list[str]
    supporting_evidence: list[str]
    provider: str
    model: str
    processing_time_ms: float = Field(ge=0.0)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class ProviderInfo(BaseModel):
    name: str
    model: str
    configured: bool
    active: bool
    description: str


class ProvidersResponse(BaseModel):
    active_provider: str
    providers: list[ProviderInfo]


class IntelligenceHealthResponse(BaseModel):
    status: Literal["healthy", "degraded"]
    provider: str
    model: str
    configured: bool
    detail: str


class ErrorResponse(BaseModel):
    error_code: str
    message: str
    request_id: str
