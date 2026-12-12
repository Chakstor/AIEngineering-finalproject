from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """App settings, read from environment variables or a local .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "local"
    openai_api_key: SecretStr | None = None
    llm_primary_model: str = "openai/gpt-4o-mini"
    suggest_prompt_version: str = "v1"
    database_url: SecretStr | None = None
    service_api_key: SecretStr | None = None


@lru_cache
def get_settings() -> Settings:
    """Return a single cached Settings instance."""
    return Settings()
