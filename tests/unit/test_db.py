"""Unit tests for the synchronous SQLAlchemy database foundation."""

import pytest

from qc_platform.config import Settings
from qc_platform.db import Base, create_db_engine
from qc_platform.errors import ConfigurationError


def test_base_metadata_has_no_domain_tables() -> None:
    """Enforce Stage 4 scope: zero domain tables registered on Base.metadata."""
    assert list(Base.metadata.tables.keys()) == []
    assert "pk" in Base.metadata.naming_convention
    assert "fk" in Base.metadata.naming_convention


def test_create_db_engine_requires_database_url() -> None:
    """Fail fast with ConfigurationError when DATABASE_URL is not set."""
    settings = Settings(_env_file=None, database_url=None)  # type: ignore[call-arg]
    with pytest.raises(ConfigurationError, match="DATABASE_URL"):
        create_db_engine(settings)
