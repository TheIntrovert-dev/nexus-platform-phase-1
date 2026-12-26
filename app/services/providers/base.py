from typing import Protocol

from app.schemas.intelligence import AIModelOutput, AnalysisRequest


class AIProvider(Protocol):
    """Provider-independent contract for AI event analysis."""

    name: str
    model: str

    def is_configured(self) -> bool: ...

    async def analyze(self, request: AnalysisRequest) -> AIModelOutput: ...
