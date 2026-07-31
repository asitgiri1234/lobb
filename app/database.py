"""Database engine, session factory and declarative base.

This module is the single place where SQLAlchemy is configured. Everything
else in the app talks to the database through the ``get_db`` dependency.
"""

import logging
from collections.abc import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    """Declarative base class that all ORM models inherit from."""


engine = create_engine(
    settings.sqlalchemy_database_uri,
    echo=settings.DB_ECHO,
    pool_size=settings.DB_POOL_SIZE,
    max_overflow=settings.DB_MAX_OVERFLOW,
    # Checks a pooled connection is still alive before handing it out, which
    # avoids "server closed the connection unexpectedly" after idle periods.
    pool_pre_ping=settings.DB_POOL_PRE_PING,
)

SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that yields a request-scoped database session.

    The session is always closed, and rolled back if the request raised, so
    connections are never leaked back into the pool in a dirty state.
    """
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def check_database_connection() -> bool:
    """Run a trivial query to confirm the database is reachable."""
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except Exception as exc:  # pragma: no cover - depends on environment
        logger.warning("Database connection check failed: %s", exc)
        return False

    logger.info("Database connection established.")
    return True
