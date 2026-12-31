"""Alembic migration environment (reads DSN strictly from environment variables)."""

import os
from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

from qc_platform.db.base import Base

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata

_ALLOWED_PREFIXES = ("postgresql://", "postgresql+psycopg://")


def _get_migration_url() -> str:
    raw = os.environ.get("MIGRATION_DATABASE_URL") or os.environ.get("DATABASE_URL")
    if not raw or not raw.strip():
        raise RuntimeError(
            "MIGRATION_DATABASE_URL (or DATABASE_URL) must be set before running migrations."
        )
    dsn = raw.strip()
    if not dsn.startswith(_ALLOWED_PREFIXES):
        raise RuntimeError(
            "Migration database URL must use postgresql:// or postgresql+psycopg://."
        )
    return dsn


def run_migrations_offline() -> None:
    """Run migrations in offline mode without opening a database connection."""
    url = _get_migration_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        compare_server_default=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in online mode using an explicit SQLAlchemy engine."""
    connectable = create_engine(_get_migration_url(), poolclass=pool.NullPool, future=True)
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            compare_server_default=True,
        )
        with context.begin_transaction():
            context.run_migrations()
    connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
