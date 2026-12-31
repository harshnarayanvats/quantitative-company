"""Unit tests for minimal application error definitions."""

from qc_platform.errors import (
    AppError,
    ConfigurationError,
    ConflictError,
    DependencyUnavailableError,
    NotFoundError,
    ValidationError,
)


def test_app_error_defaults_and_public_payload() -> None:
    """Public payload exposes only code, message, and optional request_id."""
    err = AppError()
    assert err.status_code == 500
    assert err.to_public_payload().to_dict() == {
        "code": "internal_error",
        "message": "An unexpected error occurred.",
    }
    assert err.to_public_payload(request_id="req-1").to_dict() == {
        "code": "internal_error",
        "message": "An unexpected error occurred.",
        "request_id": "req-1",
    }


def test_standard_error_subclasses_map_expected_codes_and_statuses() -> None:
    """Verify concrete subclasses expose consistent machine codes and HTTP statuses."""
    cases = [
        (ConfigurationError(), "configuration_error", 500),
        (ValidationError("bad input"), "validation_error", 400),
        (NotFoundError(), "not_found", 404),
        (ConflictError(), "conflict", 409),
        (DependencyUnavailableError(), "dependency_unavailable", 503),
    ]
    for err, expected_code, expected_status in cases:
        assert err.code == expected_code
        assert err.status_code == expected_status
        payload = err.to_public_payload(request_id="r-42").to_dict()
        assert payload["code"] == expected_code
        assert payload["request_id"] == "r-42"
