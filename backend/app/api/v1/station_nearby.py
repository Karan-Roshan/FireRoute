"""Nearby-station search.

The first stage of the dispatch flow:

    fire truck location -> **nearby stations** -> emergency availability
      -> rating filter -> Dijkstra/A* -> ETA -> ranking -> best station

This endpoint covers the first four steps. It deliberately stops short of
choosing a station, because the choice depends on road distance and this query
only knows straight-line distance.
"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models.fire_station import FireStation
from app.repositories.fire_station_repository import FireStationRepository
from app.schemas.common import ApiResponse
from app.schemas.location import (
    LATITUDE_DESCRIPTION,
    LONGITUDE_DESCRIPTION,
    MAX_LATITUDE,
    MAX_LONGITUDE,
    MIN_LATITUDE,
    MIN_LONGITUDE,
)
from app.schemas.station_nearby import NearbyStation, NearbyStationsResponse, RatingView
from app.services.rating_service import RatingService

router = APIRouter(prefix="/fire-stations", tags=["fire-stations"])

MAX_RADIUS_KM = 200.0
MAX_PAGE_SIZE = 100


def _to_view(station: FireStation, distance_km: float, ratings: RatingService) -> NearbyStation:
    info = station.capacity
    snapshot = ratings.rating_for(station)

    return NearbyStation(
        station_id=station.id,
        station_name=station.name,
        station_type=station.station_type,
        address=station.address,
        city=station.city,
        district=station.district,
        state=station.state,
        pincode=station.pincode,
        latitude=station.latitude,
        longitude=station.longitude,
        phone=station.phone,
        website=station.website,
        data_source=station.data_source,
        accepts_dispatch=info.accepts_dispatch,
        available_trucks=info.available_trucks,
        total_trucks=info.total_trucks,
        station_status=info.status,
        rating=(
            RatingView(
                rating=snapshot.rating,
                review_count=snapshot.review_count,
                source=snapshot.source,
            )
            if snapshot
            else None
        ),
        straight_line_km=round(distance_km, 3),
    )


@router.get(
    "/nearby",
    response_model=ApiResponse[NearbyStationsResponse],
    summary="Stations near a point",
)
def nearby(
    latitude: float = Query(ge=MIN_LATITUDE, le=MAX_LATITUDE, description=LATITUDE_DESCRIPTION),
    longitude: float = Query(ge=MIN_LONGITUDE, le=MAX_LONGITUDE, description=LONGITUDE_DESCRIPTION),
    radius: float = Query(
        default=10.0, gt=0, le=MAX_RADIUS_KM, description="Search radius in kilometres"
    ),
    minimum_rating: float | None = Query(
        default=None,
        ge=0,
        le=5,
        alias="minimumRating",
        description="Only stations with a stored rating at or above this value",
    ),
    dispatchable_only: bool = Query(
        default=False,
        alias="dispatchableOnly",
        description="Only stations running an dispatch service, open, with a free truck",
    ),
    state: str | None = Query(default=None, description="Filter by state"),
    district: str | None = Query(default=None),
    city: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=MAX_PAGE_SIZE, alias="pageSize"),
    db: Session = Depends(get_db),
) -> ApiResponse[NearbyStationsResponse]:
    """Find stations near a point, newest filters applied in the database.

    **This is a shortlist, not a dispatch decision.** Results are ordered by
    straight-line distance, which is only ever a lower bound on the drive: a
    station a kilometre away across a river can be five by road, or
    unreachable. The final choice routes each candidate over the road network
    with Dijkstra or A* — `POST /api/v1/route/find` does that.

    The search is a bounding box on the indexed `(latitude, longitude)` columns,
    then an exact great-circle filter to trim the corners of the box.
    """
    repository = FireStationRepository(db)
    ratings = RatingService(db)

    # Filtering, distance, ordering and paging all happen in the database, so a
    # page of twenty costs twenty rows however large the national dataset is.
    rows, total = repository.search_nearby(
        latitude,
        longitude,
        radius,
        dispatchable_only=dispatchable_only,
        minimum_rating=minimum_rating,
        state=state,
        district=district,
        city=city,
        limit=page_size,
        offset=(page - 1) * page_size,
    )

    total_pages = max(1, -(-total // page_size))  # ceiling division
    body = NearbyStationsResponse(
        stations=[_to_view(station, distance, ratings) for station, distance in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        has_next=page < total_pages,
        latitude=latitude,
        longitude=longitude,
        radius_km=radius,
    )

    return ApiResponse.ok(body, message=f"{total} stations within {radius:g} km")
