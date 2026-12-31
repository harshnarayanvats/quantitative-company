"""Unit tests for structured logging and recursive secret redaction."""

import io
import json
import uuid
from typing import Any

from pydantic import SecretStr

from qc_platform.config import AppEnv, LogLevel, Settings
from qc_platform.context import request_context
from qc_platform.logging import REDACTED, configure_logging, get_logger


def _make_settings(*, log_json: bool = True, log_level: LogLevel = LogLevel.INFO) -> Settings:
    return Settings(
        _env_file=None,  # type: ignore[call-arg]
        app_env=AppEnv.TESTING,
        log_level=log_level,
        log_json=log_json,
    )


def test_json_log_contains_standard_fields_and_request_context() -> None:
    """Structured logs must include UTC timestamp, level, service, env, and active context."""
    buf = io.StringIO()
    configure_logging(settings=_make_settings(), stream=buf)
    logger = get_logger("qc_platform.test")

    with request_context(request_id="req-abc", actor_id="eng-1"):
        logger.info("foundation_check", count=3)

    record = json.loads(buf.getvalue().strip())
    assert record["event"] == "foundation_check"
    assert record["level"] == "info"
    assert record["logger"] == "qc_platform.test"
    assert record["service"] == "qc_platform"
    assert record["environment"] == "testing"
    assert record["request_id"] == "req-abc"
    assert record["actor_id"] == "eng-1"
    assert record["count"] == 3
    assert record["timestamp"].endswith("Z")


def test_sensitive_keys_nested_structures_and_secret_str_are_redacted() -> None:
    """Secrets under sensitive keys, nested containers, or SecretStr must never appear in logs."""
    buf = io.StringIO()
    configure_logging(settings=_make_settings(), stream=buf)
    logger = get_logger("qc_platform.security")

    raw_secrets = [
        "pw-top-secret-1",
        "tok-top-secret-2",
        "nested-key-3",
        "list-secret-4",
        "wrapped-secret-5",
    ]

    logger.info(
        "sensitive_payload",
        password=raw_secrets[0],
        headers={"Authorization": f"Bearer {raw_secrets[1]}", "X-Safe": "visible"},
        nested={"api-key": raw_secrets[2], "meta": [{"client_secret": raw_secrets[3]}]},
        arbitrary_field=SecretStr(raw_secrets[4]),
    )

    output = buf.getvalue()
    for secret in raw_secrets:
        assert secret not in output

    record = json.loads(output.strip())
    assert record["password"] == REDACTED
    assert record["headers"]["Authorization"] == REDACTED
    assert record["headers"]["X-Safe"] == "visible"
    assert record["nested"]["api-key"] == REDACTED
    assert record["nested"]["meta"][0]["client_secret"] == REDACTED
    assert record["arbitrary_field"] == REDACTED


def test_inline_credentials_and_exception_messages_are_scrubbed() -> None:
    """Inline DSN passwords, Bearer tokens, and exception messages must be redacted."""
    buf = io.StringIO()
    configure_logging(settings=_make_settings(), stream=buf)
    logger = get_logger("qc_platform.errors")

    dsn_canary = f"canary-{uuid.uuid4().hex[:12]}"
    bearer_canary = ".".join(("hdr", uuid.uuid4().hex[:10], "sig"))
    fake_api_key = "-".join(("sk", "0123456789abcdef0123"))

    logger.warning(
        f"connection failed for postgresql+psycopg://qc_app:{dsn_canary}@127.0.0.1/qc",
        detail=f"Bearer {bearer_canary} / {fake_api_key}",
    )
    try:
        raise RuntimeError(f"auth failed: postgresql://user:{dsn_canary}@host/db")
    except RuntimeError:
        logger.exception("db_error")

    output = buf.getvalue()
    assert dsn_canary not in output
    assert bearer_canary not in output
    assert fake_api_key not in output
    assert REDACTED in output


def test_circular_reference_does_not_crash_redaction() -> None:
    """Cyclic payloads should be safely broken instead of triggering RecursionError."""
    buf = io.StringIO()
    configure_logging(settings=_make_settings(), stream=buf)
    logger = get_logger("qc_platform.cycle")

    cyclic: dict[str, Any] = {"label": "node"}
    cyclic["self"] = cyclic
    logger.info("cycle_event", data=cyclic)

    record = json.loads(buf.getvalue().strip())
    assert record["data"]["label"] == "node"
    assert record["data"]["self"] == "[CIRCULAR]"
