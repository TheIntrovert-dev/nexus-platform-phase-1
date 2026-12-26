from fastapi import APIRouter

from app.core.config import get_settings

router = APIRouter()


@router.get("/system")
def system_info() -> dict[str, str]:
    settings = get_settings()
    return {
        "name": settings.app_name,
        "environment": settings.app_env,
        "version": "0.2.0",
    }
