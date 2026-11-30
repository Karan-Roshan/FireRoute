"""Station queries.

Capacity now lives in `station_capacity`, so every filter on trucks,
facilities or status joins that table. The join is explicit here rather than
hidden behind a property, because a property cannot be pushed into SQL - it
would load every station in India and filter in Python.
"""

from sqlalchemy import ColumnElement, Select, func, select
from sqlalchemy.orm import Session, contains_eager

from app.models.enums import StationStatus
from app.models.fire_station import FireStation, StationCapacity, StationRating
from app.repositories.base import BaseRepository

EARTH_RADIUS_KM = 6371.0088

# Degrees of latitude per kilometre. Longitude is scaled by the cosine of the
# latitude, since meridians converge towards the poles.
_DEGREES_PER_KM = 1 / 111.32


def bounding_box(
    latitude: float, longitude: float, radius_km: float
) -> tuple[float, float, float, float]:
    """A box that fully contains the search circle.

    A box, not a circle, because `BETWEEN` on two indexed columns is what an
    index can actually serve. It over-selects at the corners; the exact distance
    filter removes those.
    """
    from math import cos, radians

    latitude_delta = radius_km * _DEGREES_PER_KM
    # Guarded so a search near a pole cannot produce an infinite span.
    cosine = max(cos(radians(latitude)), 0.01)
    longitude_delta = latitude_delta / cosine
    return (
        latitude - latitude_delta,
        latitude + latitude_delta,
        longitude - longitude_delta,
        longitude + longitude_delta,
    )


def haversine_km(latitude: float, longitude: float) -> ColumnElement[float]:
    """Great-circle distance from a fixed point, as a SQL expression.

    Computed in the database so the radius filter, the ordering and the paging
    all happen there. Doing it in Python would mean fetching every station in
    the bounding box just to discard most of them, and `total` could only ever
    be an estimate.

    The inner value is clamped to [-1, 1] because floating-point error can push
    it a hair outside the domain of `acos` for two nearly identical points,
    which raises rather than returning zero.
    """
    lat_a = func.radians(latitude)
    lat_b = func.radians(FireStation.latitude)
    delta_lng = func.radians(FireStation.longitude - longitude)

    cosine = func.sin(lat_a) * func.sin(lat_b) + func.cos(lat_a) * func.cos(lat_b) * func.cos(
        delta_lng
    )
    clamped = func.min(func.max(cosine, -1.0), 1.0)
    return EARTH_RADIUS_KM * func.acos(clamped)


class FireStationRepository(BaseRepository[FireStation]):
    def __init__(self, db: Session) -> None:
        super().__init__(FireStation, db)

    # ------------------------------------------------------------- helpers

    @staticmethod
    def _with_capacity() -> Select:
        """Base query joining the capacity table.

        `contains_eager` reuses the rows the join already returned, so reading
        `station.available_trucks` afterwards costs no second query per row.
        """
        return (
            select(FireStation)
            .join(FireStation.capacity)
            .options(contains_eager(FireStation.capacity))
        )

    # ---------------------------------------------------------------- reads

    def list_ordered(self, status: StationStatus | None = None) -> list[FireStation]:
        """All stations by name, optionally narrowed to one status."""
        stmt = self._with_capacity().order_by(FireStation.name.asc())
        if status is not None:
            stmt = stmt.where(StationCapacity.status == status)
        return list(self.db.scalars(stmt).unique().all())

    def list_accepting(self, status: StationStatus = StationStatus.ACTIVE) -> list[FireStation]:
        """Open stations that still have a free available truck."""
        stmt = self._with_capacity().where(
            StationCapacity.status == status,
            StationCapacity.available_trucks > 0,
        )
        return list(self.db.scalars(stmt).unique().all())

    def get_by_name_and_address(self, name: str, address: str) -> FireStation | None:
        """Used to reject duplicates - one building should appear once."""
        stmt = select(FireStation).where(
            func.lower(FireStation.name) == name.strip().lower(),
            func.lower(FireStation.address) == address.strip().lower(),
        )
        return self.db.scalars(stmt).unique().first()

    # ------------------------------------------------------- geographic search

    def find_available_within_bounds(
        self,
        min_latitude: float,
        max_latitude: float,
        min_longitude: float,
        max_longitude: float,
        *,
        status: StationStatus = StationStatus.ACTIVE,
    ) -> list[FireStation]:
        """Stations inside a bounding box that can accept an emergency.

        Distance is deliberately not computed here: the box is a coarse
        index-backed pre-filter, and the caller ranks the survivors properly.
        """
        stmt = self._with_capacity().where(
            StationCapacity.status == status,
            StationCapacity.available_trucks > 0,
            FireStation.latitude.between(min_latitude, max_latitude),
            FireStation.longitude.between(min_longitude, max_longitude),
        )

        return list(self.db.scalars(stmt).unique().all())

    def search_nearby(
        self,
        latitude: float,
        longitude: float,
        radius_km: float,
        *,
        dispatchable_only: bool = False,
        minimum_rating: float | None = None,
        state: str | None = None,
        city: str | None = None,
        district: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[tuple[FireStation, float]], int]:
        """Paginated radius search, for the nearby endpoint.

        Two filters, in this order and for different reasons:

        1. A **bounding box** on the indexed `(latitude, longitude)` columns.
           This is the part an index can serve, and it discards almost
           everything.
        2. An **exact great-circle distance**, which trims the corners the box
           leaves over. It cannot use an index - it is a function of two columns
           - so it only ever runs against what the box already narrowed.

        Returns `([(station, distance_km)], total)`. `total` counts distinct
        stations matching every filter, so paging is exact rather than an
        estimate.
        """
        distance = haversine_km(latitude, longitude)

        min_latitude, max_latitude, min_longitude, max_longitude = bounding_box(
            latitude, longitude, radius_km
        )

        stmt = (
            self._with_capacity()
            .add_columns(distance.label("distance_km"))
            .where(
                FireStation.latitude.between(min_latitude, max_latitude),
                FireStation.longitude.between(min_longitude, max_longitude),
                distance <= radius_km,
            )
        )

        if dispatchable_only:
            stmt = stmt.where(
                StationCapacity.accepts_dispatch.is_(True),
                StationCapacity.status == StationStatus.ACTIVE,
                StationCapacity.available_trucks > 0,
            )
        if state:
            stmt = stmt.where(func.lower(FireStation.state) == state.strip().lower())
        if district:
            stmt = stmt.where(func.lower(FireStation.district) == district.strip().lower())
        if city:
            stmt = stmt.where(func.lower(FireStation.city) == city.strip().lower())

        if minimum_rating is not None:
            # A station with no rating cannot satisfy a minimum, so an inner
            # join is correct here - filtering after an outer join would let
            # unrated rows through as NULL.
            stmt = stmt.join(StationRating, StationRating.station_id == FireStation.id).where(
                StationRating.rating >= minimum_rating
            )

        # Counted over distinct station ids: the rating join can multiply a
        # station by its number of ratings, and counting rows would inflate the
        # page count.
        count_subquery = stmt.with_only_columns(FireStation.id).order_by(None).distinct().subquery()
        total = self.db.scalar(select(func.count()).select_from(count_subquery)) or 0

        # Nearest first, with id as a tiebreak so paging is stable when two
        # stations are equidistant.
        rows = (
            self.db.execute(
                stmt.order_by(distance.asc(), FireStation.id.asc()).limit(limit).offset(offset)
            )
            .unique()
            .all()
        )

        return [(row[0], float(row[1])) for row in rows], int(total)

    def find_in_viewport(
        self,
        min_latitude: float,
        max_latitude: float,
        min_longitude: float,
        max_longitude: float,
        *,
        limit: int = 500,
    ) -> tuple[list[FireStation], int]:
        """Stations inside a map viewport.

        A bounding box rather than a radius: a map shows a rectangle, and
        forcing it through a circular dispatch search would either clip the
        corners or over-fetch to cover them.

        Returns `(rows, total)`. When `total` exceeds `limit` the caller has more
        stations in view than were returned, and should say so rather than
        quietly showing a partial map.
        """
        stmt = self._with_capacity().where(
            FireStation.latitude.between(min_latitude, max_latitude),
            FireStation.longitude.between(min_longitude, max_longitude),
        )

        count_subquery = stmt.with_only_columns(FireStation.id).order_by(None).distinct().subquery()
        total = self.db.scalar(select(func.count()).select_from(count_subquery)) or 0

        rows = list(self.db.scalars(stmt.order_by(FireStation.id).limit(limit)).unique().all())
        return rows, int(total)
