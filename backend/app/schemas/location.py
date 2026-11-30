"""Location schemas: the source point an emergency starts from."""

from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, Field

# Valid coordinate bounds, defined once.
#
# Both the Pydantic field types below and the FastAPI query parameters in
# `app.api.v1.location` are built from these constants, so a request is rejected
# at the edge with a 422 instead of slipping through and failing later while the
# response is assembled - which would waste a rate-limited geocoding call and
# report a 500 for what is really bad input.
MIN_LATITUDE, MAX_LATITUDE = -90.0, 90.0
MIN_LONGITUDE, MAX_LONGITUDE = -180.0, 180.0

LATITUDE_DESCRIPTION = "Degrees, -90 to 90"
LONGITUDE_DESCRIPTION = "Degrees, -180 to 180"

Latitude = Annotated[
    float, Field(ge=MIN_LATITUDE, le=MAX_LATITUDE, description=LATITUDE_DESCRIPTION)
]
Longitude = Annotated[
    float, Field(ge=MIN_LONGITUDE, le=MAX_LONGITUDE, description=LONGITUDE_DESCRIPTION)
]


class LocationSource(StrEnum):
    """How a coordinate was obtained.

    Recorded so the UI can say whether a point came from a typed address, the
    device's GPS, or coordinates entered by hand - useful when a route later
    looks wrong and someone asks where the origin came from.
    """

    GEOCODED = "GEOCODED"
    """Resolved from a typed address."""

    REVERSE_GEOCODED = "REVERSE_GEOCODED"
    """Coordinates from the device, described by the geocoder."""

    MANUAL = "MANUAL"
    """Coordinates entered directly."""


class LocationSuggestion(BaseModel):
    """One autocomplete candidate for a partly typed address.

    Carries coordinates, not just text: picking a suggestion must not cost a
    second, rate-limited lookup to resolve what the provider already returned.

    `name` and `context` are the display name split at the first comma - the
    place, then where it is - so the list reads like every other map search box
    instead of four near-identical lines of full postal address.
    """

    latitude: Latitude
    longitude: Longitude
    address: str
    """The provider's full display name."""

    name: str
    """The leading component: the place itself."""

    context: str = ""
    """Everything after it - city, state, country. Empty when there is none."""

    @classmethod
    def from_parts(cls, latitude: float, longitude: float, address: str) -> "LocationSuggestion":
        name, _, context = address.partition(", ")
        return cls(
            latitude=latitude,
            longitude=longitude,
            address=address,
            name=name.strip() or address,
            context=context.strip(),
        )


class LocationResponse(BaseModel):
    """A resolved source location.

    `address` may be null: a GPS fix is usable without a street name, so a
    failed reverse lookup does not fail the request.
    """

    latitude: Latitude
    longitude: Longitude
    address: str | None = None
    source: LocationSource
    provider: str
