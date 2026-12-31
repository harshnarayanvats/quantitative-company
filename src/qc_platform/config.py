"""Validated application configuration using Pydantic Settings."""

from enum import StrEnum

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_ALLOWED_POSTGRES_PREFIXES = ("postgresql://", "postgresql+psycopg://")
_PLACEHOLDER_MARKERS = ("local-dev-placeholder-change-me", "change-me-local-only")


class AppEnv(StrEnum):
    """Supported runtime environments."""

    DEVELOPMENT = "development"
    TESTING = "testing"
    STAGING = "staging"
    PRODUCTION = "production"


class LogLevel(StrEnum):
    """Supported application log levels."""

    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class Settings(BaseSettings):
    """Typed, immutable application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
        hide_input_in_errors=True,
    )

    app_env: AppEnv = AppEnv.DEVELOPMENT
    app_name: str = Field(default="qc_platform", min_length=1, max_length=64)
    log_level: LogLevel = LogLevel.INFO
    log_json: bool = True

    host: str = Field(default="127.0.0.1", min_length=1)
    port: int = Field(default=8000, ge=1, le=65535)

    database_url: SecretStr | None = Field(default=None)
    database_connect_timeout_seconds: int = Field(default=5, ge=1, le=60)
    database_statement_timeout_ms: int = Field(default=5000, ge=100, le=300_000)

    @field_validator("app_name", "host")
    @classmethod
    def _reject_blank_or_control_chars(cls, value: str) -> str:
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
            raise ValueError("Value must not contain control characters.")
        stripped = value.strip()
        if not stripped:
            raise ValueError("Value must not be blank.")
        return stripped

    @field_validator("database_url")
    @classmethod
    def _validate_database_url(cls, value: SecretStr | None) -> SecretStr | None:
        if value is None:
            return None
        raw = value.get_secret_value().strip()
        if not raw:
            raise ValueError("DATABASE_URL must not be empty when provided.")
        if not raw.startswith(_ALLOWED_POSTGRES_PREFIXES):
            raise ValueError("DATABASE_URL must use postgresql:// or postgresql+psycopg://.")
        return SecretStr(raw)

    @model_validator(mode="after")
    def _validate_non_dev_safety(self) -> "Settings":
        if self.app_env in {AppEnv.STAGING, AppEnv.PRODUCTION}:
            if not self.log_json:
                raise ValueError("LOG_JSON must be true in staging and production.")
            if self.database_url is not None:
                dsn = self.database_url.get_secret_value()
                if any(marker in dsn for marker in _PLACEHOLDER_MARKERS):
                    raise ValueError(
                        "Placeholder DATABASE_URL credentials are not allowed outside development."
                    )
        return self
