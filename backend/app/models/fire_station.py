"""Fire station models.

A station's data is split across three tables because each changes for a
different reason:

* **`fire_stations`** - the fixed facts: name, address, coordinates, contact
  details. Loaded from the bundled data files in `app/db/data`.
* **`station_capacity`** - live truck counts and status, edited from the page.
  Kept apart so the fixed facts can be reloaded without wiping a truck count
  someone set five minutes ago.
* **`station_ratings`** - one row per source, so a rating always carries where
  it came from and when it was refreshed.
"""

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy import (
    Enum as SAEnum,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, utcnow
from app.models.enums import RatingSource, StationStatus, StationType, UnmetRequirement


class FireStation(Base, TimestampMixin):
    """A fire station: where it is and how to reach it.

    Live figures - trucks and status - live in `StationCapacity`.
    """

    __tablename__ = "fire_stations"
    __table_args__ = (
        # One row per station per source, so reloading a data file can never
        # create a duplicate.
        UniqueConstraint("data_source", "source_reference", name="uk_stations_source_ref"),
        # Geographic search: a bounding box on (latitude, longitude) is the
        # first filter every nearby query applies.
        Index("idx_stations_location", "latitude", "longitude"),
        Index("idx_stations_latitude", "latitude"),
        Index("idx_stations_longitude", "longitude"),
        # Administrative lookups, coarse to fine - the order a composite index
        # has to be declared in for prefix matching to work.
        Index("idx_stations_state", "state"),
        Index("idx_stations_city", "city"),
        Index("idx_stations_district", "district"),
        Index("idx_stations_state_district_city", "state", "district", "city"),
        Index("idx_stations_pincode", "pincode"),
    )

    # Column is `station_id` as the schema specifies; the attribute stays `id`
    # so the rest of the codebase reads naturally.
    id: Mapped[int] = mapped_column("station_id", primary_key=True, autoincrement=True)

    name: Mapped[str] = mapped_column("station_name", String(255), nullable=False)
    station_type: Mapped[StationType] = mapped_column(
        SAEnum(StationType, native_enum=False, length=30),
        nullable=False,
        default=StationType.UNKNOWN,
    )

    address: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    city: Mapped[str | None] = mapped_column(String(120), nullable=True)
    district: Mapped[str | None] = mapped_column(String(120), nullable=True)
    state: Mapped[str | None] = mapped_column(String(120), nullable=True)
    pincode: Mapped[str | None] = mapped_column(String(10), nullable=True)

    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)

    phone: Mapped[str | None] = mapped_column(String(120), nullable=True)
    website: Mapped[str | None] = mapped_column(String(255), nullable=True)

    data_source: Mapped[str] = mapped_column(
        String(60),
        nullable=False,
        default="unknown",
        comment="Which data file this row came from",
    )
    source_reference: Mapped[str | None] = mapped_column(
        String(120),
        nullable=True,
        comment="The source's own identifier for the station",
    )
    last_updated: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
        server_default=func.now(),
    )

    capacity: Mapped["StationCapacity"] = relationship(
        back_populates="station",
        uselist=False,
        cascade="all, delete-orphan",
        lazy="joined",
    )
    ratings: Mapped[list["StationRating"]] = relationship(
        back_populates="station", cascade="all, delete-orphan", lazy="selectin"
    )

    # Fields the application owns live on `capacity`. These accessors keep
    # the split from leaking into every caller, and the constructor below lets a
    # station still be built in one expression.
    _CAPACITY_FIELDS = (
        "total_trucks",
        "available_trucks",
        "accepts_dispatch",
        "status",
    )

    def __init__(self, **kwargs) -> None:
        emergency = {field: kwargs.pop(field) for field in self._CAPACITY_FIELDS if field in kwargs}
        super().__init__(**kwargs)
        # Always present, so reads never have to guard against a missing row.
        self.capacity = StationCapacity(**emergency)

    def _info(self) -> "StationCapacity":
        if self.capacity is None:
            self.capacity = StationCapacity()
        return self.capacity

    @property
    def total_trucks(self) -> int:
        return self._info().total_trucks

    @total_trucks.setter
    def total_trucks(self, value: int) -> None:
        self._info().total_trucks = value

    @property
    def available_trucks(self) -> int:
        return self._info().available_trucks

    @available_trucks.setter
    def available_trucks(self, value: int) -> None:
        self._info().available_trucks = value

    @property
    def accepts_dispatch(self) -> bool:
        return self._info().accepts_dispatch

    @accepts_dispatch.setter
    def accepts_dispatch(self, value: bool) -> None:
        self._info().accepts_dispatch = value

    @property
    def status(self) -> StationStatus:
        return self._info().status

    @status.setter
    def status(self, value: StationStatus) -> None:
        self._info().status = value

    @property
    def rating(self) -> float | None:
        """The best-quality rating on file, or None.

        Sources are ranked rather than averaged: a published quality audit and a
        crowd-sourced score do not measure the same thing, and averaging them
        would produce a number that means neither.
        """
        if not self.ratings:
            return None
        preference = {
            RatingSource.GOVERNMENT_SURVEY: 0,
            RatingSource.PARTNER_API: 1,
            RatingSource.INTERNAL: 2,
            RatingSource.MANUAL: 3,
        }
        best = min(self.ratings, key=lambda r: preference.get(r.rating_source, 9))
        return best.rating

    def unmet_requirements(self) -> list[UnmetRequirement]:
        """Every reason this station cannot take an emergency, in order.

        Returns an empty list when the station is suitable. All reasons are
        collected rather than short-circuiting on the first, because the page
        shows the full explanation next to each rejected station.

        Facilities are reported per station but do not gate the decision: a
        dispatcher sees what is available and judges, rather than the system
        excluding a station on its behalf.
        """
        reasons: list[UnmetRequirement] = []
        info = self._info()

        if info.status is not StationStatus.ACTIVE:
            reasons.append(UnmetRequirement.STATION_CLOSED)
        if not info.accepts_dispatch:
            reasons.append(UnmetRequirement.NOT_ACCEPTING_DISPATCH)
        if info.available_trucks <= 0:
            reasons.append(UnmetRequirement.NO_TRUCKS_AVAILABLE)

        return reasons

    def is_suitable(self) -> bool:
        """Whether this station can take an emergency right now.

        Open, running an dispatch service, and holding a free available truck.
        """
        return not self.unmet_requirements()

    def __repr__(self) -> str:
        return (
            f"<FireStation id={self.id} name={self.name!r} city={self.city!r} state={self.state!r}>"
        )


class StationCapacity(Base, TimestampMixin):
    """Live truck counts and status for one station.

    Separate from `fire_stations` so reloading the fixed facts cannot overwrite
    how many trucks are free right now.
    """

    __tablename__ = "station_capacity"
    __table_args__ = (
        # Both are filtered on by every station search.
        Index("idx_capacity_status", "station_status"),
        Index("idx_capacity_available", "accepts_dispatch"),
        Index("idx_capacity_trucks", "available_trucks"),
        # The exact combination a nearby-with-emergency query asks for.
        Index(
            "idx_capacity_search",
            "accepts_dispatch",
            "station_status",
            "available_trucks",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    station_id: Mapped[int] = mapped_column(
        ForeignKey("fire_stations.station_id", name="fk_capacity_station", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )

    accepts_dispatch: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        comment="Whether the station runs an dispatch service at all",
    )
    total_trucks: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    available_trucks: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    status: Mapped[StationStatus] = mapped_column(
        "station_status",
        SAEnum(StationStatus, native_enum=False, length=20),
        nullable=False,
        default=StationStatus.ACTIVE,
    )

    station: Mapped["FireStation"] = relationship(back_populates="capacity")

    def __repr__(self) -> str:
        return (
            f"<StationCapacity station_id={self.station_id} "
            f"available_trucks={self.available_trucks} status={self.status}>"
        )


class StationRating(Base, TimestampMixin):
    """A rating for a station, from one source.

    One row per source rather than a single column, because provenance decides
    how a rating may be used: some providers permit a value to be stored and
    re-served, others only to be fetched and shown at request time. A rating
    that has lost its source cannot be governed by either rule.
    """

    __tablename__ = "station_ratings"
    __table_args__ = (
        UniqueConstraint("station_id", "rating_source", name="uk_ratings_station_source"),
        # Rating is a filter on the station search, so it is indexed.
        Index("idx_ratings_rating", "rating"),
        Index("idx_ratings_station", "station_id"),
    )

    id: Mapped[int] = mapped_column("rating_id", primary_key=True, autoincrement=True)
    station_id: Mapped[int] = mapped_column(
        ForeignKey("fire_stations.station_id", name="fk_ratings_station", ondelete="CASCADE"),
        nullable=False,
    )

    rating: Mapped[float] = mapped_column(Float, nullable=False, comment="0 to 5")
    review_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rating_source: Mapped[RatingSource] = mapped_column(
        SAEnum(RatingSource, native_enum=False, length=30), nullable=False
    )
    last_updated: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
        server_default=func.now(),
    )

    station: Mapped["FireStation"] = relationship(back_populates="ratings")

    def __repr__(self) -> str:
        return (
            f"<StationRating station_id={self.station_id} "
            f"rating={self.rating} source={self.rating_source}>"
        )
