"""The main route API contract.

Field names are camelCase here, matching the agreed request and response shape,
while the rest of the API uses snake_case. Pydantic's alias generator does the
translation, so the Python side stays idiomatic and both spellings are accepted
on input.
"""

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

from app.models.enums import AlgorithmType, EmergencyPriority
from app.schemas.fire_station import UnmetRequirementResponse
from app.schemas.location import Latitude, Longitude

# Human-facing names for the searches. The stored `AlgorithmType` keeps the
# machine value; this is what a dispatcher reads.
ALGORITHM_LABELS = {
    AlgorithmType.A_STAR.value: "A*",
    AlgorithmType.DIJKSTRA.value: "Dijkstra",
    AlgorithmType.HAVERSINE.value: "Haversine",
}


class CamelModel(BaseModel):
    """Serialises as camelCase, accepts either spelling on input."""

    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
    )


class StationView(CamelModel):
    """A station, in this API's camelCase spelling.

    Separate from `StationResponse` so the station-management endpoints keep
    their snake_case contract unchanged: a response should not mix the two
    spellings at different nesting levels.
    """

    id: int
    name: str
    address: str
    city: str | None = None
    district: str | None = None
    state: str | None = None
    latitude: float
    longitude: float
    total_trucks: int
    available_trucks: int
    status: str

    @classmethod
    def from_station(cls, station) -> "StationView":
        return cls(
            id=station.id,
            name=station.name,
            address=station.address,
            city=station.city,
            district=station.district,
            state=station.state,
            latitude=station.latitude,
            longitude=station.longitude,
            total_trucks=station.total_trucks,
            available_trucks=station.available_trucks,
            status=station.status.value,
        )


class RouteFindRequest(CamelModel):
    """Where the emergency is, what kind it is and how urgent."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, extra="forbid")

    source_latitude: Latitude
    source_longitude: Longitude

    priority: EmergencyPriority | None = Field(
        default=None,
        description="Priority level. Shifts the ranking weights - the more urgent, "
        "the more travel time outweighs capacity and equipment.",
    )

    algorithm: str = Field(default="AUTOMATIC", description="AUTOMATIC, DIJKSTRA or A_STAR")
    optimise_for: str = Field(default="travel_time", description="travel_time or distance")
    radius_km: float = Field(
        default=25.0,
        gt=0,
        le=200,
        description="Where to look first. Not a limit: if nothing suitable is "
        "found the search widens, and finally covers every station on file - "
        "the response reports the radius the answer actually came from.",
    )
    max_alternatives: int = Field(default=5, ge=0, le=20)


class IncidentLocation(CamelModel):
    """Where the fire truck is, and how well the road network covers it."""

    latitude: Latitude
    longitude: Longitude
    snapped_to_road_km: float = Field(
        description="Distance from the reported position to the nearest modelled road"
    )


class AlternativeStation(CamelModel):
    """A candidate that ranked behind the selection."""

    station: StationView
    distance: float = Field(description="Road distance, kilometres")
    estimated_time: float = Field(description="Travel time, minutes")
    score: float = Field(description="Composite rank; lower is better")
    route_coordinates: list[tuple[float, float]] = Field(default_factory=list)


class RejectedStation(CamelModel):
    """A station ruled out before routing, and why."""

    station: StationView
    reasons: list[UnmetRequirementResponse] = Field(default_factory=list)
    unreachable: bool = False


class RouteFindResponse(CamelModel):
    """The complete answer, ready for the page to draw."""

    incident_location: IncidentLocation
    selected_station: StationView

    distance: float = Field(description="Road distance to the selected station, kilometres")
    estimated_time: float = Field(description="ETA at the selected station, minutes")
    algorithm: str = Field(description='Which search ran, e.g. "A*"')

    route_coordinates: list[tuple[float, float]] = Field(
        description="Ordered (latitude, longitude) pairs from the fire truck to the "
        "station, ready to draw as a polyline. Real street geometry when a routing "
        "provider answered; otherwise the modelled-grid path."
    )
    route_source: str = Field(
        default="",
        description='Where the drawn geometry came from: "osrm" for real road '
        'geometry, "modelled-grid" for the internal graph path.',
    )
    follows_real_roads: bool = Field(
        default=False,
        description="True when the polyline is surveyed road geometry rather than "
        "the modelled grid. Lets the UI say so instead of implying a precision "
        "the route may not have.",
    )

    alternative_stations: list[AlternativeStation] = Field(default_factory=list)
    rejected_stations: list[RejectedStation] = Field(default_factory=list)

    priority: EmergencyPriority | None = None

    considered: int = Field(default=0, description="Stations within the search radius")
    search_radius_km: float | None = Field(
        default=None,
        description="The radius the answer came from. Larger than the one asked "
        "for when nothing suitable was near, and null when the whole database "
        "was searched - so the crew can see the run is long before setting off.",
    )
    candidate_count: int = 0
    rejected_count: int = 0
    road_network: str = Field(default="", description="Where the routing graph came from")
