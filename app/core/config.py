from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

SUPPORTED_AI_PROVIDERS = ("mock", "openai", "groq")


class Settings(BaseSettings):
    app_name: str = "NEXUS"
    app_env: str = "development"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"
    log_level: str = "INFO"

    ai_provider: Literal["mock", "openai", "groq"] = "mock"
    openai_api_key: SecretStr | None = None
    openai_model: str = Field(default="gpt-4o-mini", min_length=1, max_length=128)
    groq_api_key: SecretStr | None = None
    groq_model: str = Field(default="openai/gpt-oss-120b", min_length=1, max_length=128)
    ai_timeout_seconds: float = Field(default=30.0, gt=0.0, le=120.0)
    ai_max_retries: int = Field(default=2, ge=0, le=5)
    ai_temperature: float = Field(default=0.0, ge=0.0, le=1.0)
    ai_max_payload_bytes: int = Field(default=16384, ge=256, le=262144)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @model_validator(mode="after")
    def validate_provider_settings(self) -> "Settings":
        if self.ai_provider == "openai":
            key = (
                self.openai_api_key.get_secret_value().strip()
                if self.openai_api_key
                else ""
            )
            if not key:
                raise ValueError(
                    "OPENAI_API_KEY must be set when AI_PROVIDER is 'openai'."
                )
        elif self.ai_provider == "groq":
            key = (
                self.groq_api_key.get_secret_value().strip()
                if self.groq_api_key
                else ""
            )
            if not key:
                raise ValueError("GROQ_API_KEY must be set when AI_PROVIDER is 'groq'.")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
