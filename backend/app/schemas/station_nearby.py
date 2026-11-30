"""Schemas for the nearby-station search."""

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

from app.models.enums import RatingSource, StationStatus, StationType


class CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class RatingView(CamelModel):
    """A rating, with the source that produced it.

    The source travels with the value because it governs how the value may be
    used - a rating that has lost its provenance cannot be governed at all.
    """

    rating: float
    review_count: int
    source: RatingSource


class NearbyStation(CamelModel):
    """One station in a nearby search."""

    station_id: int
    station_name: str
    station_type: StationType

    address: str
    city: str | None = None
    district: str | None = None
    state: str | None = None
    pincode: str | None = None

    latitude: float
    longitude: float
    phone: str | None = None
    website: str | None = None
    data_source: str

    accepts_dispatch: bool
    available_trucks: int
    total_trucks: int
    station_status: StationStatus

    rating: RatingView | None = None

    straight_line_km: float = Field(
        description="Great-circle distance from the search point. A shortlisting "
        "figure only — the route distance is computed over the road network and "
        "will be larger."
    )


class NearbyStationsResponse(CamelModel):
    """A page of nearby stations."""

    stations: list[NearbyStation] = Field(default_factory=list)

    total: int = Field(description="Matches before paging")
    page: int
    page_size: int
    total_pages: int
    has_next: bool

    latitude: float
    longitude: float
    radius_km: float

    ranking_note: str = Field(
        default=(
            "Ordered by straight-line distance for shortlisting only. Final "
            "selection routes each candidate over the road network with "
            "Dijkstra/A* — see POST /api/v1/route/find."
        ),
        description="Why this order is not the dispatch order",
    )
