"""Integration tests verifying real PostgreSQL connectivity, roles, and Alembic migrations."""

import os
import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from pydantic import SecretStr
from sqlalchemy import Engine, text
from sqlalchemy.exc import ProgrammingError

from qc_platform.config import Settings
from qc_platform.db import (
    check_database_connection,
    create_db_engine,
    create_session_factory,
    session_scope,
)
from qc_platform.errors import DependencyUnavailableError

pytestmark = pytest.mark.integration


def _require_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"{name} must be set to run PostgreSQL integration tests.")
    return value


def _alembic_config(repo_root: Path) -> Config:
    return Config(str(repo_root / "alembic.ini"))


@pytest.fixture
def app_engine() -> Iterator[Engine]:
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        database_url=SecretStr(_require_env("DATABASE_URL")),
    )
    engine = create_db_engine(settings)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def migration_engine() -> Iterator[Engine]:
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        database_url=SecretStr(_require_env("MIGRATION_DATABASE_URL")),
    )
    engine = create_db_engine(settings)
    try:
        yield engine
    finally:
        engine.dispose()


def test_app_connectivity_version_and_statement_timeout(app_engine: Engine) -> None:
    """Verify psycopg v3 + SQLAlchemy 2.x connect cleanly to PostgreSQL 17 with timeouts."""
    check_database_connection(app_engine)
    with app_engine.connect() as conn:
        server_version: str = conn.execute(text("SHOW server_version_num")).scalar_one()
        timeout: str = conn.execute(text("SHOW statement_timeout")).scalar_one()
    assert int(server_version) >= 170000
    assert timeout == "5s"


def test_session_scope_commits_and_rolls_back(app_engine: Engine) -> None:
    """Verify transactional session_scope commits cleanly and rolls back on exception."""
    factory = create_session_factory(app_engine)
    with session_scope(factory) as session:
        assert session.execute(text("SELECT 1")).scalar_one() == 1

    def _run_and_fail() -> None:
        with session_scope(factory) as session:
            session.execute(text("SELECT 1"))
            raise RuntimeError("rollback")

    with pytest.raises(RuntimeError, match="rollback"):
        _run_and_fail()

    # Connection remains usable after rollback.
    check_database_connection(app_engine)


def test_least_privilege_roles_enforced(app_engine: Engine, migration_engine: Engine) -> None:
    """Ensure neither runtime nor migration role is privileged and runtime cannot run DDL."""
    for engine in (app_engine, migration_engine):
        with engine.connect() as conn:
            row = conn.execute(
                text(
                    "SELECT rolsuper, rolcreatedb, rolcreaterole, rolbypassrls "
                    "FROM pg_roles WHERE rolname = current_user"
                )
            ).one()
            assert tuple(row) == (False, False, False, False)

    with pytest.raises(ProgrammingError), app_engine.connect() as conn:
        conn.execute(text("CREATE TABLE public.should_be_denied (id int)"))


def test_alembic_empty_baseline_roundtrip(repo_root: Path, migration_engine: Engine) -> None:
    """Verify Alembic upgrades to baseline, leaves zero domain tables, downgrades, and re-ups."""
    _require_env("MIGRATION_DATABASE_URL")
    cfg = _alembic_config(repo_root)

    command.downgrade(cfg, "base")
    with migration_engine.connect() as conn:
        tables_at_base: set[str] = set(
            conn.execute(
                text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
            ).scalars()
        )
        revisions_at_base: list[str] = list(
            conn.execute(text("SELECT version_num FROM alembic_version")).scalars()
        )
    assert tables_at_base == {"alembic_version"}
    assert revisions_at_base == []

    command.upgrade(cfg, "head")
    with migration_engine.connect() as conn:
        tables_at_head: set[str] = set(
            conn.execute(
                text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
            ).scalars()
        )
        revision: str = conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
    assert revision == "0001_baseline"
    assert tables_at_head == {"alembic_version"}

    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")


def test_unreachable_database_raises_without_leaking_credentials() -> None:
    """Ensure connection failure maps to DependencyUnavailableError without DSN leakage."""
    canary = uuid.uuid4().hex
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        database_url=SecretStr(f"postgresql+psycopg://bad_user:{canary}@127.0.0.1:1/nonexistent"),
        database_connect_timeout_seconds=1,
    )
    engine = create_db_engine(settings)
    try:
        with pytest.raises(DependencyUnavailableError) as exc_info:
            check_database_connection(engine)
        assert canary not in str(exc_info.value)
    finally:
        engine.dispose()
