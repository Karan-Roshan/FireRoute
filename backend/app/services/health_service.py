"""Reports whether the service and its dependencies are ready for traffic."""

import logging
import time
from datetime import timedelta

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.settings import settings
from app.schemas.health import DOWN, UP, HealthResponse

logger = logging.getLogger(__name__)

_STARTED_AT = time.monotonic()
"""Process start, on a monotonic clock so uptime is unaffected by clock changes."""


def _format_uptime(seconds: float) -> str:
    """Render uptime the way the frontend already displays it (ISO-8601-ish)."""
    delta = timedelta(seconds=int(seconds))
    hours, remainder = divmod(int(delta.total_seconds()), 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"PT{hours}H{minutes}M{secs}S"
    if minutes:
        return f"PT{minutes}M{secs}S"
    return f"PT{secs}S"


class HealthService:
    """Verifies the database connection can actually be used, rather than only
    reporting that the process is alive.
    """

    def __init__(self, db: Session) -> None:
        self.db = db

    def _database_reachable(self) -> bool:
        try:
            self.db.execute(text("SELECT 1"))
            return True
        except SQLAlchemyError as exc:
            logger.warning("Database health check failed: %s", exc)
            return False

    def check(self) -> HealthResponse:
        database_status = UP if self._database_reachable() else DOWN

        # The service is only UP when everything it needs is also up.
        overall_status = UP if database_status == UP else DOWN

        return HealthResponse(
            service=settings.app_name,
            status=overall_status,
            database=database_status,
            profile=settings.environment,
            version=settings.app_version,
            uptime=_format_uptime(time.monotonic() - _STARTED_AT),
        )
