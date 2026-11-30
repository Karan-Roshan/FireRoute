"""Location endpoints.

Back the single page's "Enter location" and "Use My Current Location" controls:
one turns a typed address into coordinates, the other puts a street name on a
GPS fix.
"""

from fastapi import APIRouter, Depends, Query

from app.schemas.common import ApiResponse
from app.schemas.location import (
    LATITUDE_DESCRIPTION,
    LONGITUDE_DESCRIPTION,
    MAX_LATITUDE,
    MAX_LONGITUDE,
    MIN_LATITUDE,
    MIN_LONGITUDE,
    LocationResponse,
    LocationSource,
    LocationSuggestion,
)
from app.services.geocoding_service import (
    MAX_SUGGESTIONS,
    MIN_SUGGEST_LENGTH,
    GeocodingService,
)

router = APIRouter(prefix="/location", tags=["location"])


def get_service() -> GeocodingService:
    return GeocodingService()


@router.get(
    "/geocode",
    response_model=ApiResponse[LocationResponse],
    summary="Convert an address to coordinates",
)
def geocode(
    address: str = Query(min_length=2, max_length=250, description="Free-text address"),
    service: GeocodingService = Depends(get_service),
) -> ApiResponse[LocationResponse]:
    """Resolve a typed address.

    Returns 404 when no place matches - the caller should correct the address -
    and 503 when the geocoding provider itself is unreachable, which is worth
    retrying.
    """
    result = service.geocode(address)

    return ApiResponse.ok(
        LocationResponse(
            latitude=result.latitude,
            longitude=result.longitude,
            address=result.address,
            source=LocationSource.GEOCODED,
            provider=service.provider.name,
        ),
        message="Address resolved",
    )


@router.get(
    "/suggest",
    response_model=ApiResponse[list[LocationSuggestion]],
    summary="Autocomplete a partly typed address",
)
def suggest(
    query: str = Query(
        min_length=MIN_SUGGEST_LENGTH,
        max_length=250,
        description="Partly typed address, landmark or place name",
    ),
    limit: int = Query(5, ge=1, le=MAX_SUGGESTIONS, description="How many candidates to return"),
    service: GeocodingService = Depends(get_service),
) -> ApiResponse[list[LocationSuggestion]]:
    """Rank places matching what has been typed so far, best first.

    Unlike `/geocode`, no match is a 200 with an empty list rather than a 404:
    a dropdown that is still filling in is not a failed request. Each candidate
    carries its coordinates, so choosing one costs no further lookup.

    Results are cached and the provider is rate limited, but this is called as
    someone types - clients should debounce rather than fire per keystroke.
    """
    results = service.suggest(query, limit)

    return ApiResponse.ok(
        [
            LocationSuggestion.from_parts(item.latitude, item.longitude, item.address)
            for item in results
        ],
        message=f"{len(results)} suggestion(s)",
    )


@router.get(
    "/reverse",
    response_model=ApiResponse[LocationResponse],
    summary="Describe a coordinate",
)
def reverse_geocode(
    latitude: float = Query(ge=MIN_LATITUDE, le=MAX_LATITUDE, description=LATITUDE_DESCRIPTION),
    longitude: float = Query(ge=MIN_LONGITUDE, le=MAX_LONGITUDE, description=LONGITUDE_DESCRIPTION),
    service: GeocodingService = Depends(get_service),
) -> ApiResponse[LocationResponse]:
    """Put a street address on coordinates from the browser's GPS.

    Out-of-range coordinates are rejected as 422 before the provider is called,
    using the same bounds the response schema enforces. A lookup that finds no
    name still succeeds with a null address, because the coordinates alone are
    already usable.
    """
    address = service.reverse(latitude, longitude)

    return ApiResponse.ok(
        LocationResponse(
            latitude=latitude,
            longitude=longitude,
            address=address,
            source=LocationSource.REVERSE_GEOCODED if address else LocationSource.MANUAL,
            provider=service.provider.name,
        ),
        message="Coordinates resolved" if address else "Coordinates accepted, no address found",
    )
