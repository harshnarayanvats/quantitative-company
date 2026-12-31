"""Database engine, session factory, transaction scope, and connectivity check."""

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from qc_platform.config import Settings
from qc_platform.errors import ConfigurationError, DependencyUnavailableError
from qc_platform.logging import get_logger

_logger = get_logger(__name__)


def create_db_engine(settings: Settings) -> Engine:
    """Create a synchronous SQLAlchemy Engine using psycopg v3 and safe timeouts."""
    if settings.database_url is None:
        raise ConfigurationError("DATABASE_URL must be configured before creating a DB engine.")

    dsn = settings.database_url.get_secret_value()
    return create_engine(
        dsn,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=5,
        future=True,
        connect_args={
            "connect_timeout": settings.database_connect_timeout_seconds,
            "options": f"-c statement_timeout={settings.database_statement_timeout_ms}",
        },
    )


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Create a synchronous session factory bound to the given engine."""
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@contextmanager
def session_scope(session_factory: sessionmaker[Session]) -> Iterator[Session]:
    """Provide a transactional scope that commits on success and rolls back on failure."""
    session = session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def check_database_connection(engine: Engine) -> None:
    """Execute a lightweight connectivity probe without leaking connection details."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        _logger.warning("database_connectivity_check_failed", error_type=type(exc).__name__)
        raise DependencyUnavailableError("Database is currently unavailable.") from None
