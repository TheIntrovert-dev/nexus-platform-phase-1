from app.schemas.intelligence import (
    AIModelOutput,
    AnalysisRequest,
    EventClassification,
    ExplanationDetail,
    Recommendation,
    RiskLevel,
)


def _classify_event(event_type: str) -> EventClassification:
    normalized = event_type.lower()
    if normalized.startswith(("order.", "order_")):
        return EventClassification.ORDER_ACTIVITY
    if normalized.startswith(("payment.", "payment_", "charge.", "refund.")):
        return EventClassification.PAYMENT_ISSUE
    if normalized.startswith(("security.", "auth.", "login.")):
        return EventClassification.SECURITY_EVENT
    if normalized.startswith(("finance.", "financial.", "invoice.", "ledger.")):
        return EventClassification.FINANCIAL_ACTIVITY
    if normalized.startswith(("customer.", "user.", "account.")):
        return EventClassification.CUSTOMER_ACTIVITY
    if normalized.startswith(("system.", "infra.", "service.")):
        return EventClassification.SYSTEM_EVENT
    if normalized.startswith(("ops.", "operational.", "fulfillment.")):
        return EventClassification.OPERATIONAL_ISSUE
    return EventClassification.UNKNOWN


class MockAIProvider:
    """Deterministic local substitute; this is not a real AI model."""

    name = "mock"
    model = "deterministic-rules-v1"

    def is_configured(self) -> bool:
        return True

    async def analyze(self, request: AnalysisRequest) -> AIModelOutput:
        payload = request.payload
        amount = payload.get("amount")
        currency = payload.get("currency", "unknown")
        payment_status = payload.get("payment_status")
        customer_age_days = payload.get("customer_age_days")

        classification = _classify_event(request.event_type)
        identified_risks: list[str] = []
        supporting_evidence: list[str] = [f"Event type observed: {request.event_type}."]
        risk_score = 15
        confidence_score = 0.72

        if isinstance(amount, (int, float)) and not isinstance(amount, bool):
            supporting_evidence.append(f"Reported amount: {amount} {currency}.")
            if amount >= 500_000:
                identified_risks.append(
                    "High-value transaction amount exceeds threshold (500,000)."
                )
                risk_score += 30
                confidence_score = max(confidence_score, 0.84)

        if payment_status == "pending":
            identified_risks.append("Payment status is still pending settlement.")
            supporting_evidence.append("payment_status is 'pending'.")
            risk_score += 15
        elif payment_status == "failed":
            identified_risks.append("Payment attempt reported as failed.")
            supporting_evidence.append("payment_status is 'failed'.")
            risk_score += 25
            classification = EventClassification.PAYMENT_ISSUE

        if (
            isinstance(customer_age_days, int)
            and not isinstance(customer_age_days, bool)
            and customer_age_days < 7
        ):
            identified_risks.append("Customer account is less than 7 days old.")
            supporting_evidence.append(
                f"customer_age_days reported as {customer_age_days}."
            )
            risk_score += 25
            confidence_score = max(confidence_score, 0.88)

        risk_score = min(risk_score, 100)

        if risk_score >= 80:
            risk_level = RiskLevel.CRITICAL
            recommendation = Recommendation.ESCALATE
        elif risk_score >= 60:
            risk_level = RiskLevel.HIGH
            recommendation = Recommendation.MANUAL_REVIEW
        elif risk_score >= 30:
            risk_level = RiskLevel.MEDIUM
            recommendation = Recommendation.MANUAL_REVIEW
        else:
            risk_level = RiskLevel.LOW
            recommendation = Recommendation.MONITOR

        if not identified_risks:
            risk_summary = (
                "No configured mock risk indicators were triggered by this event."
            )
        else:
            risk_summary = (
                f"{len(identified_risks)} advisory risk indicator(s) were detected "
                "using deterministic rules. These are not proof of fraud."
            )

        return AIModelOutput(
            classification=classification,
            risk_level=risk_level,
            risk_score=risk_score,
            confidence_score=round(confidence_score, 2),
            recommendation=recommendation,
            explanation=ExplanationDetail(
                classification=(
                    f"Mapped event_type '{request.event_type}' to "
                    f"'{classification.value}'."
                ),
                risks=risk_summary,
                recommendation=(
                    f"Advisory action '{recommendation.value}' recommended for "
                    "policy-gated review; no automated execution occurs."
                ),
                confidence=(
                    "Deterministic mock confidence reflects the number of "
                    "recognized fields evaluated."
                ),
            ),
            identified_risks=identified_risks,
            supporting_evidence=supporting_evidence,
        )
