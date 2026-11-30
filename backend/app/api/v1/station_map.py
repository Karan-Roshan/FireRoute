"""Station markers for a map viewport.

Separate from `/fire-stations/nearby`, which answers a dispatch question - "what
could take this patient, within a fire truck's reach". This answers a browsing
question: "what is on the screen right now". They differ in shape (a rectangle,
not a circle), in size (hundreds of markers, not a shortlist) and in payload
(enough to draw a pin, not enough to rank).

Serving them from one endpoint would mean either clipping the corners of the
viewport or over-fetching to cover them, and forcing dispatch-sized payloads
through a pan-and-zoom loop.
"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models.fire_station import FireStation
from app.repositories.fire_station_repository import FireStationRepository
from app.schemas.common import ApiResponse
from app.schemas.location import MAX_LATITUDE, MAX_LONGITUDE, MIN_LATITUDE, MIN_LONGITUDE
from app.schemas.station_map import StationMapResponse, StationMarker

router = APIRouter(prefix="/fire-stations", tags=["fire-stations"])

# Beyond this the map is unreadable anyway, and the payload starts to cost more
# than the markers are worth. The response says when it has been reached.
MAX_MARKERS = 500


def _to_marker(station: FireStation) -> StationMarker:
    info = station.capacity
    return StationMarker(
        id=station.id,
        name=station.name,
        latitude=station.latitude,
        longitude=station.longitude,
        city=station.city,
        state=station.state,
        available_trucks=info.available_trucks,
        accepts_dispatch=info.accepts_dispatch,
        status=info.status,
        is_suitable=station.is_suitable(),
    )


@router.get(
    "/map",
    response_model=ApiResponse[StationMapResponse],
    summary="Station markers inside a map viewport",
)
def stations_in_viewport(
    min_latitude: float = Query(ge=MIN_LATITUDE, le=MAX_LATITUDE, alias="minLatitude"),
    max_latitude: float = Query(ge=MIN_LATITUDE, le=MAX_LATITUDE, alias="maxLatitude"),
    min_longitude: float = Query(ge=MIN_LONGITUDE, le=MAX_LONGITUDE, alias="minLongitude"),
    max_longitude: float = Query(ge=MIN_LONGITUDE, le=MAX_LONGITUDE, alias="maxLongitude"),
    limit: int = Query(default=MAX_MARKERS, ge=1, le=MAX_MARKERS),
    db: Session = Depends(get_db),
) -> ApiResponse[StationMapResponse]:
    """Every station inside the given bounding box, as lightweight markers.

    Called as the map is panned and zoomed, so the payload carries only what a
    pin and its popup need. Ranking, routing and capacity management each have
    their own endpoint.
    """
    if min_latitude > max_latitude or min_longitude > max_longitude:
        min_latitude, max_latitude = (
            min(min_latitude, max_latitude),
            max(min_latitude, max_latitude),
        )
        min_longitude, max_longitude = (
            min(min_longitude, max_longitude),
            max(min_longitude, max_longitude),
        )

    rows, total = FireStationRepository(db).find_in_viewport(
        min_latitude, max_latitude, min_longitude, max_longitude, limit=limit
    )

    body = StationMapResponse(
        stations=[_to_marker(station) for station in rows],
        total=total,
        returned=len(rows),
        truncated=total > len(rows),
    )
    return ApiResponse.ok(body, message=f"{len(rows)} stations in view")
