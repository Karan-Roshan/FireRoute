"""Declarative base and the timestamp columns every table shares."""

from datetime import UTC, datetime

from sqlalchemy import DateTime, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow() -> datetime:
    """Timezone-aware UTC now, used as the Python-side column default."""
    return datetime.now(UTC)


class Base(DeclarativeBase):
    """Base class for every ORM model."""


class TimestampMixin:
    """Adds `created_at` / `updated_at` to a table.

    Defaults are applied by SQLAlchemy rather than the database so the values
    are identical on MySQL and SQLite, and `onupdate` means no service has to
    remember to touch `updated_at`.
    """

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
        server_default=func.now(),
    )
