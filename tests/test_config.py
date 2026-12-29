"""Application settings tests."""

from pathlib import Path

from app.core.config import Settings

from scripts.configure_compose_env import main as configure_compose_env
from scripts.configure_demo_credentials import main as configure_demo_credentials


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


def test_demo_credential_setup_is_private_and_idempotent(tmp_path, monkeypatch, capsys) -> None:
    repository = Path(__file__).resolve().parents[1]
    monkeypatch.chdir(tmp_path)
    Path(".env.example").write_text(
        (repository / ".env.example").read_text(encoding="utf-8"), encoding="utf-8"
    )

    configure_demo_credentials()
    first = Path(".env").read_text(encoding="utf-8")
    first_output = capsys.readouterr().out
    assert "no credentials were printed" in first_output
    accounts = next(
        line.partition("=")[2]
        for line in first.splitlines()
        if line.startswith("DEMO_PROFESSIONAL_ACCOUNTS=")
    )
    clinician, facility = accounts.split(",")
    assert clinician.endswith(":reviewer")
    assert facility.endswith(":synthetic-lagos-demo-001")
    assert len(clinician.partition(":")[0]) >= 40
    assert len(facility.partition(":")[0]) >= 40
    assert Path(".env").stat().st_mode & 0o777 == 0o600

    configure_demo_credentials()
    assert Path(".env").read_text(encoding="utf-8") == first
    assert accounts not in capsys.readouterr().out


def test_compose_environment_setup_is_private_and_idempotent(tmp_path, monkeypatch, capsys) -> None:
    repository = Path(__file__).resolve().parents[1]
    monkeypatch.chdir(tmp_path)
    Path(".env.example").write_text(
        (repository / ".env.example").read_text(encoding="utf-8"), encoding="utf-8"
    )

    configure_compose_env()
    first = Path(".env").read_text(encoding="utf-8")
    assert "Local Compose settings are ready" in capsys.readouterr().out
    password = next(
        line.partition("=")[2]
        for line in first.splitlines()
        if line.startswith("POSTGRES_PASSWORD=")
    )
    database_url = next(
        line.partition("=")[2]
        for line in first.splitlines()
        if line.startswith("DATABASE_URL=")
    )
    assert len(password) >= 40
    assert database_url.startswith("postgresql+psycopg://community_health_ai:")
    assert password in database_url
    assert Path(".env").stat().st_mode & 0o777 == 0o600

    configure_compose_env()
    assert Path(".env").read_text(encoding="utf-8") == first
    assert password not in capsys.readouterr().out
