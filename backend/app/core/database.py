"""SQLAlchemy 2.0 database engine, declarative base, mixins, and session management."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Generator

from sqlalchemy import DateTime, Engine, String, create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings, get_settings


def utc_now() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


def generate_uuid() -> str:
    """Generate a string UUID4 primary key."""
    return str(uuid.uuid4())


class Base(DeclarativeBase):
    """Base ORM class for all SupplySync database models."""


class TimestampMixin:
    """Provides created_at and updated_at UTC timestamp columns."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


class TenantMixin:
    """Provides organization_id tenant isolation column."""

    organization_id: Mapped[str] = mapped_column(
        String(36), index=True, nullable=False
    )


def build_engine(settings: Settings | None = None) -> Engine:
    """Create a configured SQLAlchemy engine for PostgreSQL or SQLite."""
    cfg = settings or get_settings()
    if cfg.is_sqlite:
        connect_args = {"check_same_thread": False}
        kwargs: dict[str, object] = {
            "connect_args": connect_args,
            "echo": cfg.database_echo,
        }
        if ":memory:" in cfg.database_url:
            kwargs["poolclass"] = StaticPool
        engine = create_engine(cfg.database_url, **kwargs)

        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        return engine

    return create_engine(
        cfg.database_url,
        echo=cfg.database_echo,
        pool_pre_ping=True,
        pool_size=cfg.database_pool_size,
        max_overflow=cfg.database_max_overflow,
    )


engine = build_engine()
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, class_=Session)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a transactional database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_database_health(db: Session) -> bool:
    """Verify database connectivity with a lightweight SELECT 1 probe."""
    try:
        db.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
