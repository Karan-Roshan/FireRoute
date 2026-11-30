"""Station ratings, and the terms under which they may be held.

Rating providers differ in what they permit, and the difference is legal rather
than technical:

* Some allow a value to be **stored** and re-served - a published quality audit,
  a licensed partner feed, or ratings this system computes from its own trips.
* Others allow a value only to be **fetched and displayed** at request time,
  with no persistence. Google Maps Platform is the obvious example: its terms
  forbid storing Places content, including ratings.

So a provider declares `may_persist`. Providers that permit storage are written
to `station_ratings`; providers that do not are queried live and held in a
short-lived in-memory cache that never reaches the database. Nothing else in the
codebase has to know which kind it is dealing with.

**No provider here scrapes anything.** A provider is an API client bound by its
own terms, and one that forbids storage is honoured by not storing.
"""

import logging
import threading
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.enums import RatingSource
from app.models.fire_station import FireStation, StationRating

logger = logging.getLogger(__name__)

MIN_RATING, MAX_RATING = 0.0, 5.0


@dataclass(frozen=True, slots=True)
class RatingSnapshot:
    """A rating as a provider reported it."""

    rating: float
    review_count: int
    source: RatingSource

    def __post_init__(self) -> None:
        if not MIN_RATING <= self.rating <= MAX_RATING:
            raise ValueError(f"Rating {self.rating} is outside {MIN_RATING}-{MAX_RATING}")
        if self.review_count < 0:
            raise ValueError("Review count cannot be negative")


class RatingProvider(ABC):
    """A source of station ratings."""

    source: RatingSource

    may_persist: bool = False
    """Whether this provider's terms allow the value to be stored.

    Defaults to False: a provider that has not explicitly stated it may be
    stored must not be, and the safe default is the one that cannot create a
    licensing breach by omission.
    """

    @abstractmethod
    def fetch(self, station: FireStation) -> RatingSnapshot | None:
        """Return the current rating, or None if the provider has none."""


class ManualRatingProvider(RatingProvider):
    """Ratings entered by an operator of this system.

    Storable: the data is this deployment's own.
    """

    source = RatingSource.MANUAL
    may_persist = True

    def __init__(self, values: dict[int, RatingSnapshot] | None = None) -> None:
        self._values = values or {}

    def set(self, station_id: int, rating: float, review_count: int = 1) -> None:
        self._values[station_id] = RatingSnapshot(
            rating=rating, review_count=review_count, source=self.source
        )

    def fetch(self, station: FireStation) -> RatingSnapshot | None:
        return self._values.get(station.id)


class _TtlCache:
    """A short-lived in-memory cache, for ratings that must not be persisted."""

    def __init__(self, ttl_seconds: int = 300) -> None:
        self._ttl = ttl_seconds
        self._entries: dict[int, tuple[float, RatingSnapshot | None]] = {}
        self._lock = threading.Lock()

    def get(self, key: int) -> tuple[bool, RatingSnapshot | None]:
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                return False, None
            expires_at, value = entry
            if expires_at < time.monotonic():
                del self._entries[key]
                return False, None
            return True, value

    def put(self, key: int, value: RatingSnapshot | None) -> None:
        with self._lock:
            self._entries[key] = (time.monotonic() + self._ttl, value)

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()


class RatingService:
    """Reads and refreshes station ratings, respecting each provider's terms."""

    def __init__(self, db: Session, providers: list[RatingProvider] | None = None) -> None:
        self.db = db
        self.providers = providers or []
        self._volatile = _TtlCache()

    # ----------------------------------------------------------------- read

    def stored_rating(self, station_id: int) -> StationRating | None:
        """The best stored rating for a station, by source preference."""
        stmt = (
            select(StationRating)
            .where(StationRating.station_id == station_id)
            .order_by(StationRating.rating.desc())
        )
        return self.db.scalars(stmt).first()

    def rating_for(self, station: FireStation) -> RatingSnapshot | None:
        """The rating to display, stored or live.

        Stored values are preferred because they are free; a non-persistable
        provider is consulted only when nothing is on file, and its answer is
        cached in memory rather than written down.
        """
        stored = self.stored_rating(station.id)
        if stored is not None:
            return RatingSnapshot(
                rating=stored.rating,
                review_count=stored.review_count,
                source=stored.rating_source,
            )

        for provider in self.providers:
            if provider.may_persist:
                continue
            hit, cached = self._volatile.get(station.id)
            if hit:
                return cached
            snapshot = provider.fetch(station)
            self._volatile.put(station.id, snapshot)
            if snapshot is not None:
                return snapshot
        return None

    # ---------------------------------------------------------------- write

    def record(self, station_id: int, snapshot: RatingSnapshot) -> StationRating:
        """Store a rating, upserting on `(station, source)`.

        One row per source, so refreshing a partner feed cannot silently
        overwrite an operator's own assessment.
        """
        existing = self.db.scalars(
            select(StationRating).where(
                StationRating.station_id == station_id,
                StationRating.rating_source == snapshot.source,
            )
        ).first()

        if existing is None:
            existing = StationRating(
                station_id=station_id,
                rating=snapshot.rating,
                review_count=snapshot.review_count,
                rating_source=snapshot.source,
            )
            self.db.add(existing)
        else:
            existing.rating = snapshot.rating
            existing.review_count = snapshot.review_count

        self.db.commit()
        return existing

    def refresh(self, stations: list[FireStation]) -> int:
        """Refresh every storable provider for the given stations.

        Providers that forbid storage are skipped entirely - they are consulted
        at read time instead, and writing them here is exactly the breach the
        architecture exists to prevent.
        """
        written = 0
        for provider in self.providers:
            if not provider.may_persist:
                logger.debug(
                    "Skipping %s during refresh: its terms forbid storage",
                    provider.source.value,
                )
                continue

            for station in stations:
                snapshot = provider.fetch(station)
                if snapshot is not None:
                    self.record(station.id, snapshot)
                    written += 1
        return written
