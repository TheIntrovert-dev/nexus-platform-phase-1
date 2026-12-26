import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.services.intelligence import build_provider
from app.services.providers.groq import GROQ_BASE_URL, GroqProvider
from app.services.providers.mock import MockAIProvider
from app.services.providers.openai import OpenAIProvider


def test_default_settings_use_mock_provider() -> None:
    settings = Settings(_env_file=None)
    assert settings.ai_provider == "mock"
    provider = build_provider(settings)
    assert isinstance(provider, MockAIProvider)


def test_openai_provider_requires_api_key() -> None:
    with pytest.raises(ValidationError, match="OPENAI_API_KEY"):
        Settings(_env_file=None, ai_provider="openai", openai_api_key=None)


def test_openai_provider_rejects_blank_api_key() -> None:
    with pytest.raises(ValidationError, match="OPENAI_API_KEY"):
        Settings(_env_file=None, ai_provider="openai", openai_api_key="   ")


def test_openai_provider_selection_and_secret_masking() -> None:
    settings = Settings(
        _env_file=None,
        ai_provider="openai",
        openai_api_key="sk-test-secret-value",
        openai_model="gpt-4o-mini",
    )
    assert "sk-test-secret-value" not in repr(settings)
    provider = build_provider(settings)
    assert isinstance(provider, OpenAIProvider)
    assert provider.model == "gpt-4o-mini"
    assert provider.is_configured() is True


def test_groq_provider_requires_api_key() -> None:
    with pytest.raises(ValidationError, match="GROQ_API_KEY"):
        Settings(_env_file=None, ai_provider="groq", groq_api_key=None)


def test_groq_provider_selection_and_secret_masking() -> None:
    settings = Settings(
        _env_file=None,
        ai_provider="groq",
        groq_api_key="gsk-test-secret-value",
        groq_model="llama-3.3-70b-versatile",
    )
    assert "gsk-test-secret-value" not in repr(settings)
    provider = build_provider(settings)
    assert isinstance(provider, GroqProvider)
    assert provider.name == "groq"
    assert provider.model == "llama-3.3-70b-versatile"
    assert provider.base_url == GROQ_BASE_URL
    assert provider.is_configured() is True
