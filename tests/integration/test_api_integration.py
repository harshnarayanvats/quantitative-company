"""Integration tests exercising the minimal FastAPI app against real PostgreSQL."""

import os

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from qc_platform import __version__
from qc_platform.api import create_app
from qc_platform.config import AppEnv, Settings

pytestmark = pytest.mark.integration


def _app_settings() -> Settings:
    dsn = os.environ.get("DATABASE_URL", "").strip()
    if not dsn:
        raise RuntimeError("DATABASE_URL must be set for API integration tests.")
    return Settings(
        _env_file=None,  # type: ignore[call-arg]
        app_env=AppEnv.TESTING,
        database_url=SecretStr(dsn),
    )


def test_readyz_reports_ready_against_live_postgres() -> None:
    """Verify /readyz returns 200 and /healthz + /version succeed with live PostgreSQL."""
    with TestClient(create_app(settings=_app_settings())) as client:
        ready = client.get("/readyz", headers={"X-Request-ID": "int-ready-1"})
        assert ready.status_code == 200
        assert ready.json() == {"status": "ready", "database": "ok"}
        assert ready.headers["X-Request-ID"] == "int-ready-1"

        assert client.get("/healthz").status_code == 200
        assert client.get("/version").json()["version"] == __version__
