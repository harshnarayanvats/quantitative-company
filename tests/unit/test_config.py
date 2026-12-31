"""Unit tests for validated application configuration."""

import uuid

import pytest
from pydantic import SecretStr
from pydantic import ValidationError as PydanticValidationError

from qc_platform.config import AppEnv, LogLevel, Settings


def test_default_settings_are_safe_for_local_development() -> None:
    """Verify defaults bind locally, use development mode, and emit JSON logs."""
    settings = Settings(_env_file=None)  # type: ignore[call-arg]
    assert settings.app_env is AppEnv.DEVELOPMENT
    assert settings.app_name == "qc_platform"
    assert settings.log_level is LogLevel.INFO
    assert settings.log_json is True
    assert settings.host == "127.0.0.1"
    assert settings.port == 8000
    assert settings.database_url is None


def test_database_url_is_masked_in_repr_and_str() -> None:
    """Ensure SecretStr hides database credentials in representations."""
    canary = uuid.uuid4().hex
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        database_url=SecretStr(f"postgresql+psycopg://qc_app:{canary}@127.0.0.1:5432/qc"),
    )
    assert canary not in repr(settings)
    assert canary not in str(settings)


def test_invalid_database_url_scheme_is_rejected_without_leaking_secret() -> None:
    """Reject non-PostgreSQL schemes and ensure the secret input is not echoed."""
    canary = uuid.uuid4().hex
    with pytest.raises(PydanticValidationError) as exc_info:
        Settings(
            _env_file=None,  # type: ignore[call-arg]
            database_url=SecretStr(f"mysql://user:{canary}@127.0.0.1:3306/db"),
        )
    assert canary not in str(exc_info.value)


def test_empty_database_url_is_rejected() -> None:
    """Reject blank DATABASE_URL strings."""
    with pytest.raises(PydanticValidationError):
        Settings(_env_file=None, database_url=SecretStr("   "))  # type: ignore[call-arg]


@pytest.mark.parametrize("bad_port", [0, -1, 65536, 99999])
def test_invalid_port_is_rejected(bad_port: int) -> None:
    """Reject ports outside TCP valid bounds."""
    with pytest.raises(PydanticValidationError):
        Settings(_env_file=None, port=bad_port)  # type: ignore[call-arg]


def test_control_chars_in_app_name_or_host_are_rejected() -> None:
    """Reject control characters that could enable header or log injection."""
    with pytest.raises(PydanticValidationError):
        Settings(_env_file=None, app_name="qc\nplatform")  # type: ignore[call-arg]
    with pytest.raises(PydanticValidationError):
        Settings(_env_file=None, host="127.0.0.1\r\n")  # type: ignore[call-arg]


def test_production_rejects_non_json_logging() -> None:
    """Require structured JSON logging in staging and production environments."""
    with pytest.raises(PydanticValidationError):
        Settings(_env_file=None, app_env=AppEnv.PRODUCTION, log_json=False)  # type: ignore[call-arg]


def test_staging_and_production_reject_placeholder_database_password() -> None:
    """Block accidental reuse of .env.example placeholder credentials outside development."""
    with pytest.raises(PydanticValidationError):
        Settings(
            _env_file=None,  # type: ignore[call-arg]
            app_env=AppEnv.STAGING,
            database_url=SecretStr(
                "postgresql+psycopg://qc_app:local-dev-placeholder-change-me@db:5432/qc"
            ),
        )


def test_settings_load_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify environment variables populate typed fields correctly."""
    monkeypatch.setenv("APP_ENV", "testing")
    monkeypatch.setenv("LOG_LEVEL", "WARNING")
    monkeypatch.setenv("PORT", "9001")
    settings = Settings(_env_file=None)  # type: ignore[call-arg]
    assert settings.app_env is AppEnv.TESTING
    assert settings.log_level is LogLevel.WARNING
    assert settings.port == 9001
