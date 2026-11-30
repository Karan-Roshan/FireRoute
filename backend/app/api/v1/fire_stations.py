"""Station endpoints.

The single page reads from here to show every station with its suitability,
and station staff write back capacity changes through the availability PATCH.
"""

from http import HTTPStatus

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models.enums import StationStatus
from app.schemas.common import ApiResponse
from app.schemas.fire_station import (
    StationAvailabilityUpdate,
    StationListResponse,
    StationRequest,
    StationResponse,
)
from app.services.fire_station_service import FireStationService

router = APIRouter(prefix="/fire-stations", tags=["fire-stations"])


def get_service(db: Session = Depends(get_db)) -> FireStationService:
    return FireStationService(db)


@router.get(
    "",
    response_model=ApiResponse[StationListResponse],
    summary="List stations with their suitability",
)
def list_stations(
    status: StationStatus | None = Query(default=None, description="Filter by station status"),
    suitable_only: bool = Query(
        default=False,
        description="Return only suitable stations. Off by default, because the "
        "page shows suitable and unsuitable stations together.",
    ),
    service: FireStationService = Depends(get_service),
) -> ApiResponse[StationListResponse]:
    result = service.list_stations(status=status, suitable_only=suitable_only)
    return ApiResponse.ok(result, message="Stations retrieved")


@router.get(
    "/{station_id}",
    response_model=ApiResponse[StationResponse],
    summary="Get one station",
)
def get_station(
    station_id: int = Path(gt=0),
    service: FireStationService = Depends(get_service),
) -> ApiResponse[StationResponse]:
    station = service.get_station(station_id)
    return ApiResponse.ok(station, message="Station retrieved")


@router.post(
    "",
    response_model=ApiResponse[StationResponse],
    status_code=HTTPStatus.CREATED,
    summary="Register a station",
)
def create_station(
    payload: StationRequest,
    service: FireStationService = Depends(get_service),
) -> ApiResponse[StationResponse]:
    station = service.create_station(payload)
    return ApiResponse.ok(station, message="Station created")


@router.put(
    "/{station_id}",
    response_model=ApiResponse[StationResponse],
    summary="Replace a station",
)
def replace_station(
    payload: StationRequest,
    station_id: int = Path(gt=0),
    service: FireStationService = Depends(get_service),
) -> ApiResponse[StationResponse]:
    """Full replace. For a capacity change only, use the availability PATCH."""
    station = service.replace_station(station_id, payload)
    return ApiResponse.ok(station, message="Station updated")


@router.patch(
    "/{station_id}/availability",
    response_model=ApiResponse[StationResponse],
    summary="Update trucks or status",
)
def update_availability(
    payload: StationAvailabilityUpdate,
    station_id: int = Path(gt=0),
    service: FireStationService = Depends(get_service),
) -> ApiResponse[StationResponse]:
    """The hot path: station staff push a changed truck count without restating
    the whole record. Any omitted field is left untouched.
    """
    station = service.update_availability(station_id, payload)
    return ApiResponse.ok(station, message="Station availability updated")
