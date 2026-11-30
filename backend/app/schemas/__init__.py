"""Pydantic schemas - the DTO layer.

These are the only types that cross the HTTP boundary. ORM models from
`app.models` are deliberately never serialised directly, so the database schema
and the public API can evolve independently.
"""

from app.schemas.common import ApiResponse, ErrorResponse
from app.schemas.fire_station import (
    StationAvailabilityUpdate,
    StationListResponse,
    StationRequest,
    StationResponse,
    UnmetRequirementResponse,
)
from app.schemas.health import HealthResponse
from app.schemas.location import Latitude, LocationResponse, LocationSource, Longitude
from app.schemas.route import RouteFindRequest, RouteFindResponse

__all__ = [
    "ApiResponse",
    "ErrorResponse",
    "HealthResponse",
    "Latitude",
    "Longitude",
    "LocationResponse",
    "LocationSource",
    "StationRequest",
    "StationResponse",
    "StationAvailabilityUpdate",
    "StationListResponse",
    "UnmetRequirementResponse",
    "RouteFindRequest",
    "RouteFindResponse",
]
