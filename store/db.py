from __future__ import annotations

import os
from contextlib import contextmanager
from functools import lru_cache
from typing import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, declarative_base, sessionmaker


# A shared declarative base keeps model metadata centralized for table creation and migrations.
Base = declarative_base()

DATABASE_URL = os.getenv(
    "POSTGRES_URL",
    "postgresql+psycopg://user:pass@localhost:5432/sentiment_engine",
)

@lru_cache(maxsize=1)
def get_engine():
    # pool_pre_ping avoids stale pooled connections, which matters for long-running scheduler processes.
    return create_engine(
        DATABASE_URL,
        echo=os.getenv("DATABASE_ECHO", "false").lower() == "true",
        pool_pre_ping=True,
    )


@lru_cache(maxsize=1)
def get_session_factory():
    return sessionmaker(bind=get_engine(), autoflush=False, autocommit=False, expire_on_commit=False)


def init_db() -> None:
    """Create tables for local development and demos."""
    # Using metadata.create_all keeps the assignment runnable without requiring Alembic wiring first.
    Base.metadata.create_all(bind=get_engine())


def get_session() -> Iterator[Session]:
    """FastAPI dependency for request-scoped sessions."""
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()


@contextmanager
def session_scope() -> Iterator[Session]:
    """Transactional helper for background jobs and consumers."""
    session = get_session_factory()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
