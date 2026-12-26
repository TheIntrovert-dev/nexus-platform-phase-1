import pytest

from app.core.config import Settings, get_settings


@pytest.fixture(autouse=True)
def force_mock_provider_in_tests(monkeypatch: pytest.MonkeyPatch) -> None:
    """Prevent local .env files from triggering live paid AI calls during tests."""
    monkeypatch.setenv("AI_PROVIDER", "mock")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    get_settings.cache_clear()
    monkeypatch.setattr(
        "app.services.intelligence.get_settings",
        lambda: Settings(_env_file=None, ai_provider="mock"),
    )
    monkeypatch.setattr(
        "app.api.routes.intelligence.get_settings",
        lambda: Settings(_env_file=None, ai_provider="mock"),
    )
    # Also cover FastAPI Depends(get_settings) using the original function object.
    from app.main import app

    app.dependency_overrides[get_settings] = lambda: Settings(
        _env_file=None, ai_provider="mock"
    )
    yield
    app.dependency_overrides.pop(get_settings, None)
    get_settings.cache_clear()
