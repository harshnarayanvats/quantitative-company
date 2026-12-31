"""Unit tests for the minimal CLI entrypoint."""

import json
import uuid

import pytest

from qc_platform import __version__
from qc_platform.cli import main


def test_cli_version(capsys: pytest.CaptureFixture[str]) -> None:
    """version subcommand outputs package name and version."""
    code = main(["version"])
    captured = capsys.readouterr()
    assert code == 0
    assert captured.out.strip() == f"qc_platform {__version__}"


def test_cli_check_config_redacts_database_url(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """check-config reports database_configured without ever printing credentials."""
    canary = uuid.uuid4().hex
    monkeypatch.setenv("APP_ENV", "testing")
    monkeypatch.setenv("DATABASE_URL", f"postgresql+psycopg://qc_app:{canary}@127.0.0.1:5432/qc")

    code = main(["check-config"])
    captured = capsys.readouterr()
    assert code == 0
    assert canary not in captured.out
    assert canary not in captured.err
    payload = json.loads(captured.out)
    assert payload["database_configured"] is True
    assert payload["app_env"] == "testing"


def test_cli_check_config_fails_safely_on_invalid_env(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Invalid configuration returns exit code 1 without leaking secret inputs."""
    canary = uuid.uuid4().hex
    monkeypatch.setenv("DATABASE_URL", f"mysql://bad:{canary}@127.0.0.1/db")

    code = main(["check-config"])
    captured = capsys.readouterr()
    assert code == 1
    assert canary not in captured.out
    assert canary not in captured.err
    assert "Configuration validation failed" in captured.err
