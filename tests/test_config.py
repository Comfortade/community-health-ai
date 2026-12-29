"""Application settings tests."""

from app.core.config import Settings


def test_settings_load_from_environment(monkeypatch) -> None:
    monkeypatch.setenv("APP_NAME", "Test Health Service")
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_ECHO", "true")

    settings = Settings(_env_file=None)

    assert settings.app_name == "Test Health Service"
    assert settings.app_env == "test"
    assert settings.database_echo is True


def test_settings_have_safe_local_defaults() -> None:
    settings = Settings(_env_file=None)

    assert settings.app_env == "development"
    assert settings.database_url == "sqlite+pysqlite:///./.tools/community-health-ai.sqlite"
    assert settings.demo_patient_token == ""
    assert settings.demo_professional_accounts == ""
    assert settings.database_echo is False
    assert settings.cors_allowed_origins == "http://127.0.0.1:5173,http://localhost:5173"


def test_cors_origins_can_be_overridden_for_a_loopback_test_server(monkeypatch) -> None:
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", "http://127.0.0.1:15173")

    settings = Settings(_env_file=None)

    assert settings.cors_allowed_origins == "http://127.0.0.1:15173"


def test_model_paths_and_mode_use_documented_environment_names(monkeypatch) -> None:
    monkeypatch.setenv("INFERENCE_MODE", "local")
    monkeypatch.setenv("CHAI_QWEN_MLX_PATH", ".tools/qwen-test-path")
    monkeypatch.setenv("CHAI_WHISPER_PCM_MLX_PATH", ".tools/pidgin-test-path")

    settings = Settings(_env_file=None)

    assert settings.inference_mode == "local"
    assert str(settings.qwen_model_path) == ".tools/qwen-test-path"
    assert str(settings.whisper_pidgin_path) == ".tools/pidgin-test-path"
