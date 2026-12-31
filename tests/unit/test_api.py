"""Unit tests for the minimal FastAPI application factory and endpoints."""

import io
import json
import uuid

from fastapi.testclient import TestClient
from pydantic import SecretStr

from qc_platform import __version__
from qc_platform.api import create_app
from qc_platform.config import AppEnv, Settings
from qc_platform.db import create_db_engine
from qc_platform.errors import ConflictError
from qc_platform.logging import configure_logging


def _settings(*, app_env: AppEnv = AppEnv.TESTING) -> Settings:
    return Settings(_env_file=None, app_env=app_env)  # type: ignore[call-arg]


def test_healthz_and_version_endpoints() -> None:
    """Verify /healthz and /version return safe minimal payloads and echo valid request ID."""
    with TestClient(create_app(settings=_settings())) as client:
        health = client.get("/healthz", headers={"X-Request-ID": "valid-req-123"})
        assert health.status_code == 200
        assert health.json() == {"status": "ok"}
        assert health.headers["X-Request-ID"] == "valid-req-123"

        ver = client.get("/version")
        assert ver.status_code == 200
        assert ver.json() == {
            "name": "qc_platform",
            "version": __version__,
            "environment": "testing",
        }
        assert ver.headers["X-Request-ID"]


def test_invalid_request_id_header_is_replaced() -> None:
    """Reject unsafe X-Request-ID values and replace them with a generated ID."""
    with TestClient(create_app(settings=_settings())) as client:
        res = client.get("/healthz", headers={"X-Request-ID": "bad id; injected"})
        assert res.status_code == 200
        assert res.headers["X-Request-ID"] != "bad id; injected"
        assert len(res.headers["X-Request-ID"]) == 32


def test_readyz_returns_503_when_database_unconfigured() -> None:
    """Readiness check must fail closed with 503 when DATABASE_URL is absent."""
    with TestClient(create_app(settings=_settings())) as client:
        res = client.get("/readyz", headers={"X-Request-ID": "ready-unconf-1"})
        assert res.status_code == 503
        assert res.json() == {
            "status": "not_ready",
            "database": "unconfigured",
            "request_id": "ready-unconf-1",
        }


def test_readyz_returns_safe_503_when_database_unreachable() -> None:
    """Readiness failure must never leak database credentials or driver internals."""
    canary = uuid.uuid4().hex
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        app_env=AppEnv.TESTING,
        database_url=SecretStr(f"postgresql+psycopg://bad:{canary}@127.0.0.1:1/missing"),
        database_connect_timeout_seconds=1,
    )
    engine = create_db_engine(settings)
    try:
        with TestClient(create_app(settings=settings, engine=engine)) as client:
            res = client.get("/readyz", headers={"X-Request-ID": "ready-down-1"})
            assert res.status_code == 503
            assert res.json() == {
                "status": "not_ready",
                "database": "unavailable",
                "request_id": "ready-down-1",
            }
            assert canary not in res.text
    finally:
        engine.dispose()


def test_error_handlers_return_safe_envelopes() -> None:
    """AppError maps cleanly and unexpected exceptions never leak internal details."""
    canary = f"internal-secret-{uuid.uuid4().hex}"
    app = create_app(settings=_settings())

    @app.get("/_test/conflict")
    def _raise_conflict() -> None:
        raise ConflictError("Already exists.")

    @app.get("/_test/boom")
    def _raise_boom() -> None:
        raise RuntimeError(canary)

    with TestClient(app, raise_server_exceptions=False) as client:
        conflict = client.get("/_test/conflict", headers={"X-Request-ID": "err-1"})
        assert conflict.status_code == 409
        assert conflict.json() == {
            "code": "conflict",
            "message": "Already exists.",
            "request_id": "err-1",
        }

        boom = client.get("/_test/boom", headers={"X-Request-ID": "err-2"})
        assert boom.status_code == 500
        assert boom.json() == {
            "code": "internal_error",
            "message": "An unexpected error occurred.",
            "request_id": "err-2",
        }
        assert canary not in boom.text

        missing = client.get("/does-not-exist", headers={"X-Request-ID": "err-3"})
        assert missing.status_code == 404
        assert missing.json()["code"] == "http_error"
        assert missing.json()["request_id"] == "err-3"


def test_production_disables_openapi_docs() -> None:
    """OpenAPI schema and interactive docs must be disabled in production."""
    with TestClient(create_app(settings=_settings(app_env=AppEnv.PRODUCTION))) as client:
        assert client.get("/docs").status_code == 404
        assert client.get("/redoc").status_code == 404
        assert client.get("/openapi.json").status_code == 404


def test_request_log_excludes_query_string_secrets() -> None:
    """Middleware logs path only, never query strings that may carry tokens."""
    canary = uuid.uuid4().hex
    buf = io.StringIO()
    app = create_app(settings=_settings())
    configure_logging(settings=_settings(), stream=buf)

    with TestClient(app) as client:
        res = client.get(f"/healthz?token={canary}", headers={"X-Request-ID": "log-1"})
        assert res.status_code == 200

    output = buf.getvalue()
    lines = [json.loads(line) for line in output.splitlines() if line.strip()]
    app_logs = [entry for entry in lines if str(entry.get("logger", "")).startswith("qc_platform")]
    assert canary not in json.dumps(app_logs)
    req_logs = [entry for entry in app_logs if entry.get("event") == "http_request_completed"]
    assert len(req_logs) == 1
    assert req_logs[0]["path"] == "/healthz"
    assert req_logs[0]["request_id"] == "log-1"
