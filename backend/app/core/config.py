"""Environment-based application settings."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field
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
        "postgresql+psycopg://community_health_ai@localhost:5432/community_health_ai"
    )
    database_echo: bool = False
    cors_allowed_origins: str = "http://127.0.0.1:5173,http://localhost:5173"
    upload_storage_dir: Path = Path("data/uploads")
    max_upload_bytes: int = Field(default=10 * 1024 * 1024, gt=0)
    guest_session_cookie_name: str = "community_health_guest"
    guest_session_hours: int = Field(default=24, gt=0, le=168)
    cookie_secure: bool = False
    inference_mode: Literal["local", "mock"] = "local"
    whisper_english_path: Path = Field(
        default=Path(".tools/native-mlx/english-whisper"),
        validation_alias=AliasChoices("CHAI_WHISPER_EN_MLX_PATH", "WHISPER_ENGLISH_PATH"),
    )
    whisper_pidgin_path: Path = Field(
        default=Path(".tools/native-mlx/african-voices-naija-small"),
        validation_alias=AliasChoices("CHAI_WHISPER_PCM_MLX_PATH", "WHISPER_PIDGIN_PATH"),
    )
    qwen_model_path: Path = Field(
        default=Path(
            ".tools/hf-cache/models--Qwen--Qwen3.5-2B/snapshots/15852e8c16360a2fea060d615a32b45270f8a8fc"
        ),
        validation_alias=AliasChoices("CHAI_QWEN_MLX_PATH", "QWEN_MODEL_PATH"),
    )
    medgemma_model_path: Path = Field(
        default=Path(
            ".tools/hf-cache/models--mlx-community--medgemma-1.5-4b-it-4bit/snapshots/762746b7a72b0b68dd8fa3f9aea5dc3980674d23"
        ),
        validation_alias=AliasChoices("CHAI_MEDGEMMA_MLX_PATH", "MEDGEMMA_MODEL_PATH"),
    )
    e5_model_path: Path = Field(
        default=Path(
            ".tools/hf-cache/models--intfloat--multilingual-e5-small/snapshots/614241f622f53c4eeff9890bdc4f31cfecc418b3"
        ),
        validation_alias=AliasChoices("CHAI_E5_MODEL_PATH", "E5_MODEL_PATH"),
    )
    demo_patient_token: str = "REMOVED_STATIC_DEMO_CREDENTIAL"
    demo_professional_accounts: str = (
        "REMOVED_STATIC_DEMO_CREDENTIAL:reviewer,REMOVED_STATIC_DEMO_CREDENTIAL:synthetic-lagos-demo-001"
    )
    osrm_base_url: str | None = None


@lru_cache
def get_settings() -> Settings:
    """Return one cached settings instance for application startup and requests."""
    return Settings()
