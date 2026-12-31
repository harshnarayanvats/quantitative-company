"""Shared pytest fixtures for the qc_platform engineering foundation."""

from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session")
def repo_root() -> Path:
    """Return the root directory of the Source Code repository."""
    return REPO_ROOT
