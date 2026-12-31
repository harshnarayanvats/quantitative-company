"""Structured logging using structlog with recursive secret redaction."""

import logging
import re
import sys
from collections.abc import Mapping, MutableMapping
from typing import Any, TextIO

import structlog
from pydantic import SecretStr

from qc_platform.config import Settings
from qc_platform.context import get_request_context

REDACTED = "[REDACTED]"
_MAX_REDACTION_DEPTH = 12

_SENSITIVE_KEY_TOKENS = (
    "password",
    "passwd",
    "pwd",
    "secret",
    "token",
    "api_key",
    "apikey",
    "authorization",
    "auth_header",
    "cookie",
    "private_key",
    "access_key",
    "client_secret",
    "database_url",
    "dsn",
    "credential",
    "session_id",
)

_VALUE_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    # URLs containing embedded userinfo credentials (e.g. postgresql://user:pass@host/db)
    (re.compile(r"([a-zA-Z][a-zA-Z0-9+.-]*://[^:/\s@]+:)([^@\s]+)(@)"), rf"\1{REDACTED}\3"),
    # Authorization headers
    (re.compile(r"(?i)\b(Bearer|Basic)\s+[A-Za-z0-9._~+/=-]+"), rf"\1 {REDACTED}"),
    # Common cloud/API key formats
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), REDACTED),
    (re.compile(r"\bghp_[A-Za-z0-9]{20,}\b"), REDACTED),
    (re.compile(r"\bsk-[A-Za-z0-9]{16,}\b"), REDACTED),
    (re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"), REDACTED),
    # PEM private key blocks
    (
        re.compile(
            r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?-----END [A-Z0-9 ]*PRIVATE KEY-----",
            re.DOTALL,
        ),
        REDACTED,
    ),
)


def _is_sensitive_key(key: object) -> bool:
    if not isinstance(key, str):
        return False
    normalized = key.lower().replace("-", "_")
    return any(token in normalized for token in _SENSITIVE_KEY_TOKENS)


def _scrub_string(value: str) -> str:
    scrubbed = value
    for pattern, replacement in _VALUE_PATTERNS:
        scrubbed = pattern.sub(replacement, scrubbed)
    return scrubbed


def _redact_value(value: Any, *, depth: int, seen: set[int]) -> Any:
    if isinstance(value, SecretStr):
        return REDACTED
    if isinstance(value, str):
        return _scrub_string(value)
    if depth >= _MAX_REDACTION_DEPTH:
        return "[TRUNCATED]"
    if isinstance(value, Mapping):
        obj_id = id(value)
        if obj_id in seen:
            return "[CIRCULAR]"
        seen.add(obj_id)
        try:
            return {
                k: REDACTED
                if _is_sensitive_key(k)
                else _redact_value(v, depth=depth + 1, seen=seen)
                for k, v in value.items()
            }
        finally:
            seen.discard(obj_id)
    if isinstance(value, (list, tuple, set, frozenset)):
        obj_id = id(value)
        if obj_id in seen:
            return "[CIRCULAR]"
        seen.add(obj_id)
        try:
            items = [_redact_value(item, depth=depth + 1, seen=seen) for item in value]
            if isinstance(value, tuple):
                return tuple(items)
            return items
        finally:
            seen.discard(obj_id)
    return value


def _inject_context(
    _logger: Any,
    _method_name: str,
    event_dict: MutableMapping[str, Any],
) -> MutableMapping[str, Any]:
    ctx = get_request_context()
    if ctx is not None:
        event_dict.setdefault("request_id", ctx.request_id)
        if ctx.actor_id is not None:
            event_dict.setdefault("actor_id", ctx.actor_id)
    return event_dict


def _redact_event_dict(
    _logger: Any,
    _method_name: str,
    event_dict: MutableMapping[str, Any],
) -> MutableMapping[str, Any]:
    seen: set[int] = set()
    for key in list(event_dict.keys()):
        if _is_sensitive_key(key):
            event_dict[key] = REDACTED
        else:
            event_dict[key] = _redact_value(event_dict[key], depth=0, seen=seen)
    return event_dict


def configure_logging(
    *,
    settings: Settings | None = None,
    stream: TextIO | None = None,
) -> None:
    """Configure structlog and stdlib logging with UTC timestamps and secret redaction."""
    effective = settings if settings is not None else Settings()
    level = getattr(logging, effective.log_level.value, logging.INFO)
    output_stream = stream if stream is not None else sys.stdout

    def _inject_service_metadata(
        _logger: Any,
        _method_name: str,
        event_dict: MutableMapping[str, Any],
    ) -> MutableMapping[str, Any]:
        event_dict.setdefault("service", effective.app_name)
        event_dict.setdefault("environment", effective.app_env.value)
        return event_dict

    renderer: structlog.types.Processor = (
        structlog.processors.JSONRenderer()
        if effective.log_json
        else structlog.dev.ConsoleRenderer(colors=False)
    )

    shared_processors: list[structlog.types.Processor] = [
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        _inject_service_metadata,
        _inject_context,
        structlog.processors.format_exc_info,
        _redact_event_dict,
    ]

    formatter = structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=shared_processors,
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            renderer,
        ],
    )

    handler = logging.StreamHandler(output_stream)
    handler.setFormatter(formatter)

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.addHandler(handler)
    root_logger.setLevel(level)

    structlog.configure(
        processors=[
            *shared_processors,
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=False,
    )


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    """Return a structured logger bound to the given module name."""
    logger: structlog.stdlib.BoundLogger = structlog.get_logger(name)
    return logger
