"""SQLAlchemy engine, session factory and the FastAPI session dependency."""

from collections.abc import Generator

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.settings import settings


def _create_engine() -> Engine:
    """Build the engine, applying the options each backend actually needs.

    SQLite ignores pool sizing and needs `check_same_thread=False` because
    FastAPI serves requests from a thread pool; MySQL needs `pool_pre_ping` so
    a connection dropped by the server's idle timeout is discovered and
    replaced instead of surfacing as a failed request.
    """
    if settings.is_sqlite:
        return create_engine(
            settings.database_url,
            echo=settings.db_echo,
            connect_args={"check_same_thread": False},
        )

    return create_engine(
        settings.database_url,
        echo=settings.db_echo,
        pool_size=settings.db_pool_size,
        max_overflow=5,
        pool_pre_ping=True,
        pool_recycle=3600,
    )


engine = _create_engine()

SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    """Yield a request-scoped session and always close it.

    Used as a FastAPI dependency: `db: Session = Depends(get_db)`.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
