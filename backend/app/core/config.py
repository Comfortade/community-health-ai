"""Environment-based application settings."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Settings loaded from environment variables and an optional project .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Community Health AI"
    app_env: str = "development"
    database_url: str = (
        "postgresql+psycopg://community_health_ai@localhost:5432/"
        "community_health_ai"
    )
    database_echo: bool = False


@lru_cache
def get_settings() -> Settings:
    """Return one cached settings instance for application startup and requests."""
    return Settings()
