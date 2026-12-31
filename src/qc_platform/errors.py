"""Minimal, consistent application error definitions."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ErrorPayload:
    """Safe, caller-facing error payload."""

    code: str
    message: str
    request_id: str | None = None

    def to_dict(self) -> dict[str, str]:
        """Serialize the error payload without internal details."""
        data = {"code": self.code, "message": self.message}
        if self.request_id is not None:
            data["request_id"] = self.request_id
        return data


class AppError(Exception):
    """Base exception for expected, safely reportable application errors."""

    default_code: str = "internal_error"
    default_message: str = "An unexpected error occurred."
    status_code: int = 500

    def __init__(
        self,
        message: str | None = None,
        *,
        code: str | None = None,
        status_code: int | None = None,
    ) -> None:
        self.message = message if message is not None else self.default_message
        self.code = code if code is not None else self.default_code
        if status_code is not None:
            self.status_code = status_code
        super().__init__(self.message)

    def to_public_payload(self, *, request_id: str | None = None) -> ErrorPayload:
        """Build a safe public payload exposing only code, message, and optional request ID."""
        return ErrorPayload(code=self.code, message=self.message, request_id=request_id)


class ConfigurationError(AppError):
    """Raised when application configuration is invalid or unsafe."""

    default_code = "configuration_error"
    default_message = "Application configuration is invalid."
    status_code = 500


class ValidationError(AppError):
    """Raised when supplied input fails validation."""

    default_code = "validation_error"
    default_message = "The request payload is invalid."
    status_code = 400


class NotFoundError(AppError):
    """Raised when a requested resource does not exist."""

    default_code = "not_found"
    default_message = "The requested resource was not found."
    status_code = 404


class ConflictError(AppError):
    """Raised when an operation conflicts with current state."""

    default_code = "conflict"
    default_message = "The request conflicts with the current resource state."
    status_code = 409


class DependencyUnavailableError(AppError):
    """Raised when an external or downstream dependency is unavailable."""

    default_code = "dependency_unavailable"
    default_message = "A required service dependency is currently unavailable."
    status_code = 503
