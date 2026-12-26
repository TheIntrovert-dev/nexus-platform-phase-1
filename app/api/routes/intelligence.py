from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.exceptions.ai_exceptions import AIConfigurationError
from app.schemas.intelligence import (
    AnalysisRequest,
    AnalysisResponse,
    ErrorResponse,
    IntelligenceHealthResponse,
    ProvidersResponse,
)
from app.services.intelligence import (
    IntelligenceService,
    build_provider,
    get_intelligence_service,
    list_provider_info,
)

router = APIRouter()


@router.post(
    "/analyze",
    response_model=AnalysisResponse,
    responses={
        413: {"model": ErrorResponse, "description": "Payload too large"},
        429: {"model": ErrorResponse, "description": "AI provider rate limited"},
        502: {"model": ErrorResponse, "description": "AI provider or response error"},
        503: {"model": ErrorResponse, "description": "AI provider unavailable"},
        504: {"model": ErrorResponse, "description": "AI provider timed out"},
    },
    summary="Analyze a business event",
    description=(
        "Evaluates a structured business event using the configured AI provider "
        "and returns a strictly validated, advisory-only intelligence response."
    ),
)
async def analyze_event(
    request: AnalysisRequest,
    service: Annotated[IntelligenceService, Depends(get_intelligence_service)],
) -> AnalysisResponse:
    return await service.analyze(request)


@router.get(
    "/health",
    response_model=IntelligenceHealthResponse,
    summary="Check AI intelligence engine health",
)
def intelligence_health(
    settings: Annotated[Settings, Depends(get_settings)],
) -> IntelligenceHealthResponse:
    try:
        provider = build_provider(settings)
        configured = provider.is_configured()
        status = "healthy" if configured else "degraded"
        detail = (
            "Active AI provider is configured and ready."
            if configured
            else "Active AI provider is missing required configuration."
        )
        return IntelligenceHealthResponse(
            status=status,
            provider=provider.name,
            model=provider.model,
            configured=configured,
            detail=detail,
        )
    except AIConfigurationError:
        if settings.ai_provider == "openai":
            fallback_model = settings.openai_model
        elif settings.ai_provider == "groq":
            fallback_model = settings.groq_model
        else:
            fallback_model = "unknown"
        return IntelligenceHealthResponse(
            status="degraded",
            provider=settings.ai_provider,
            model=fallback_model,
            configured=False,
            detail="Active AI provider is not properly configured.",
        )


@router.get(
    "/providers",
    response_model=ProvidersResponse,
    summary="List available AI providers",
)
def list_providers(
    settings: Annotated[Settings, Depends(get_settings)],
) -> ProvidersResponse:
    return ProvidersResponse(
        active_provider=settings.ai_provider,
        providers=list_provider_info(settings),
    )
