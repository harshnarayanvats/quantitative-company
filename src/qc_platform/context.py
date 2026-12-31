"""Minimal request-scoped execution context (request ID and optional actor ID only)."""

import re
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass

_REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,128}$")
_ACTOR_ID_PATTERN = re.compile(r"^[A-Za-z0-9._:@-]{1,128}$")


def new_request_id() -> str:
    """Generate a new random request identifier."""
    return uuid.uuid4().hex


def _validate_identifier(value: str, pattern: re.Pattern[str], field_name: str) -> str:
    if not pattern.fullmatch(value):
        raise ValueError(f"Invalid {field_name} format.")
    return value


@dataclass(frozen=True, slots=True)
class RequestContext:
    """Immutable context attached to the current execution flow."""

    request_id: str
    actor_id: str | None = None

    def __post_init__(self) -> None:
        _validate_identifier(self.request_id, _REQUEST_ID_PATTERN, "request_id")
        if self.actor_id is not None:
            _validate_identifier(self.actor_id, _ACTOR_ID_PATTERN, "actor_id")


_CURRENT_CONTEXT: ContextVar[RequestContext | None] = ContextVar(
    "qc_platform_request_context",
    default=None,
)


def get_request_context() -> RequestContext | None:
    """Return the active RequestContext, or None if no context is bound."""
    return _CURRENT_CONTEXT.get()


@contextmanager
def request_context(
    *,
    request_id: str | None = None,
    actor_id: str | None = None,
) -> Iterator[RequestContext]:
    """Bind a RequestContext for the duration of the block and restore the prior one on exit."""
    ctx = RequestContext(
        request_id=request_id if request_id is not None else new_request_id(),
        actor_id=actor_id,
    )
    token = _CURRENT_CONTEXT.set(ctx)
    try:
        yield ctx
    finally:
        _CURRENT_CONTEXT.reset(token)
