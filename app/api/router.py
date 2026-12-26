from fastapi import APIRouter

from app.api.routes.health import router as health_router
from app.api.routes.intelligence import router as intelligence_router
from app.api.routes.policies import router as policies_router
from app.api.routes.system import router as system_router

api_router = APIRouter()
api_router.include_router(health_router, tags=["health"])
api_router.include_router(system_router, tags=["system"])
api_router.include_router(
    intelligence_router,
    prefix="/intelligence",
    tags=["AI Intelligence"],
)
api_router.include_router(
    policies_router,
    prefix="/policies",
    tags=["Policy Engine"],
)
