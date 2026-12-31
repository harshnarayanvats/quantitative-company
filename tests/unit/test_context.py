"""Unit tests for request-scoped context management."""

import pytest

from qc_platform.context import RequestContext, get_request_context, request_context


def test_context_is_none_by_default() -> None:
    """No context should be active outside a request_context block."""
    assert get_request_context() is None


def test_request_context_generates_id_and_restores_on_exit() -> None:
    """Auto-generated request ID should bind inside the block and clear on exit."""
    with request_context() as ctx:
        assert ctx.request_id
        assert ctx.actor_id is None
        assert get_request_context() == ctx
    assert get_request_context() is None


def test_nested_context_restores_previous_on_exception() -> None:
    """Exiting via exception must still restore the enclosing context."""

    def _enter_and_fail() -> None:
        with request_context(request_id="inner-2", actor_id="bob") as inner:
            assert get_request_context() == inner
            raise RuntimeError("boom")

    with request_context(request_id="outer-1", actor_id="alice"):
        with pytest.raises(RuntimeError, match="boom"):
            _enter_and_fail()
        restored = get_request_context()
        assert restored == RequestContext(request_id="outer-1", actor_id="alice")
    assert get_request_context() is None


def test_context_rejects_log_injection_characters() -> None:
    """Reject newlines, spaces, or oversized values in request_id and actor_id."""
    with pytest.raises(ValueError, match="Invalid request_id format"):
        RequestContext(request_id="bad\nrequest")
    with pytest.raises(ValueError, match="Invalid request_id format"):
        RequestContext(request_id="x" * 129)
    with pytest.raises(ValueError, match="Invalid actor_id format"):
        RequestContext(request_id="ok-1", actor_id="user\r\ninjected")


def test_context_has_no_tenancy_fields() -> None:
    """Enforce APPR-11: context exposes request_id and actor_id only."""
    ctx = RequestContext(request_id="req-123", actor_id="ops:1")
    assert not hasattr(ctx, "tenant_id")
