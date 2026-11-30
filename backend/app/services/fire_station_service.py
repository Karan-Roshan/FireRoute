"""Station management: capacity, facilities and suitability.

This is the only layer that decides anything about a station - routes stay
thin, and the repository only runs SQL.
"""

import logging

from sqlalchemy.orm import Session

from app.exceptions.api_exceptions import BadRequestError, ConflictError, ResourceNotFoundError
from app.models.enums import StationStatus
from app.models.fire_station import FireStation
from app.repositories.fire_station_repository import FireStationRepository
from app.schemas.fire_station import (
    StationAvailabilityUpdate,
    StationListResponse,
    StationRequest,
    StationResponse,
    UnmetRequirementResponse,
)

logger = logging.getLogger(__name__)


class FireStationService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repository = FireStationRepository(db)

    # ------------------------------------------------------------------ read

    @staticmethod
    def to_response(station: FireStation) -> StationResponse:
        """Map a station, annotated with its suitability.

        Suitability is attached on every read so the page can render suitable
        and unsuitable stations in one pass, each carrying its own reason.
        """
        unmet = station.unmet_requirements()
        return StationResponse(
            id=station.id,
            name=station.name,
            address=station.address,
            latitude=station.latitude,
            longitude=station.longitude,
            total_trucks=station.total_trucks,
            available_trucks=station.available_trucks,
            accepts_dispatch=station.accepts_dispatch,
            status=station.status,
            is_suitable=not unmet,
            unmet_requirements=[UnmetRequirementResponse.from_requirement(r) for r in unmet],
        )

    def list_stations(
        self,
        status: StationStatus | None = None,
        suitable_only: bool = False,
    ) -> StationListResponse:
        """Every station, each marked suitable or not.

        Unsuitable stations are returned by default rather than filtered out:
        the single page shows both, so a dispatcher can see that the nearest
        station was skipped and why. `suitable_only` is available for
        callers that genuinely want the shortlist.
        """
        stations = self.repository.list_ordered(status=status)
        items = [self.to_response(h) for h in stations]

        suitable_count = sum(1 for item in items if item.is_suitable)

        if suitable_only:
            items = [item for item in items if item.is_suitable]

        return StationListResponse(
            total=len(stations),
            suitable_count=suitable_count,
            unsuitable_count=len(stations) - suitable_count,
            stations=items,
        )

    def get_entity(self, station_id: int) -> FireStation:
        """Load a station or raise 404. Used by every write path."""
        station = self.repository.get(station_id)
        if station is None:
            raise ResourceNotFoundError("Fire station", station_id)
        return station

    def get_station(self, station_id: int) -> StationResponse:
        return self.to_response(self.get_entity(station_id))

    # ----------------------------------------------------------------- write

    def create_station(self, payload: StationRequest) -> StationResponse:
        existing = self.repository.get_by_name_and_address(payload.name, payload.address)
        if existing is not None:
            raise ConflictError(f"A station named {payload.name!r} already exists at that address")

        station = FireStation(**payload.model_dump())
        self.repository.add(station)
        self.db.commit()

        logger.info("Created station id=%s name=%r", station.id, station.name)
        return self.to_response(station)

    def replace_station(self, station_id: int, payload: StationRequest) -> StationResponse:
        """Full replace (PUT). The schema has already checked the truck counts."""
        station = self.get_entity(station_id)

        clash = self.repository.get_by_name_and_address(payload.name, payload.address)
        if clash is not None and clash.id != station_id:
            raise ConflictError(
                f"Another station named {payload.name!r} already exists at that address"
            )

        for field, value in payload.model_dump().items():
            setattr(station, field, value)

        self.db.commit()
        logger.info("Replaced station id=%s", station_id)
        return self.to_response(station)

    def update_availability(
        self, station_id: int, payload: StationAvailabilityUpdate
    ) -> StationResponse:
        """Apply a partial availability change (PATCH).

        The truck rules are enforced here, not in the schema: a partial payload
        cannot validate itself, because whether the new `available_trucks` fits
        depends on the `total_trucks` already stored.
        """
        station = self.get_entity(station_id)
        changes = payload.model_dump(exclude_unset=True)

        available = changes.get("available_trucks", station.available_trucks)

        if available > station.total_trucks:
            raise BadRequestError(
                f"Available trucks ({available}) cannot exceed "
                f"total trucks ({station.total_trucks})"
            )

        for field, value in changes.items():
            setattr(station, field, value)

        self.db.commit()
        logger.info("Updated availability for station id=%s fields=%s", station_id, list(changes))
        return self.to_response(station)
