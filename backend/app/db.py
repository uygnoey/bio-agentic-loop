"""Database engine / session / Base setup.

Portable across PostgreSQL (runtime, ``psycopg`` v3) and SQLite (offline tests).

URL resolution order:
  1. ``DATABASE_URL``      — runtime Postgres (e.g. ``postgresql+psycopg://...``)
  2. ``TEST_DATABASE_URL`` — test Postgres if provided
  3. SQLite fallback       — when neither env var is set (offline path)

The SQLite fallback uses an on-disk file by default so it works across the
multi-connection request lifecycle; set ``SQLITE_PATH`` to override (use
``:memory:`` for an in-memory DB in single-process tests).
"""

from __future__ import annotations

import os
from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""


def _normalize_url(url: str) -> str:
    """Pin the psycopg v3 driver for plain Postgres URLs.

    Accepts ``postgres://`` / ``postgresql://`` (e.g. from a managed DB) and
    rewrites them to ``postgresql+psycopg://`` so we use psycopg v3, never the
    legacy psycopg2 default.
    """
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


def resolve_database_url() -> str:
    """Resolve the active database URL from the environment."""
    raw = os.getenv("DATABASE_URL") or os.getenv("TEST_DATABASE_URL")
    if raw:
        return _normalize_url(raw)
    sqlite_path = os.getenv("SQLITE_PATH", "bioml.db")
    return f"sqlite:///{sqlite_path}"


def create_db_engine(url: str | None = None) -> Engine:
    """Create a SQLAlchemy engine with driver-appropriate options."""
    url = url or resolve_database_url()
    parsed = make_url(url)
    kwargs: dict = {"future": True, "pool_pre_ping": True}
    if parsed.get_backend_name() == "sqlite":
        # Allow cross-thread use (FastAPI runs handlers in a threadpool) and
        # share a single in-memory DB across connections when applicable.
        kwargs["connect_args"] = {"check_same_thread": False}
        if parsed.database in (None, "", ":memory:"):
            from sqlalchemy.pool import StaticPool

            kwargs["poolclass"] = StaticPool
        kwargs.pop("pool_pre_ping", None)
    return create_engine(url, **kwargs)


# Module-level engine + session factory (lazily resolved from env at import).
engine: Engine = create_db_engine()
SessionLocal = sessionmaker(
    bind=engine, autoflush=False, autocommit=False, expire_on_commit=False, class_=Session
)


def get_session() -> Iterator[Session]:
    """FastAPI dependency yielding a scoped session, closed after the request."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def create_all() -> None:
    """Create all tables. Import models so they register on ``Base.metadata``."""
    from app import models  # noqa: F401  (side-effect: registers mappers)

    Base.metadata.create_all(bind=engine)


def drop_all() -> None:
    """Drop all tables (test teardown helper). Destructive."""
    from app import models  # noqa: F401

    Base.metadata.drop_all(bind=engine)
