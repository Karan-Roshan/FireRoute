"""Lightweight station markers for the map."""

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

from app.models.enums import StationStatus


class CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class StationMarker(CamelModel):
    """Just enough to draw a pin and open its popup.

    Deliberately smaller than the nearby-search view: this is fetched again on
    every pan, so anything a marker does not need is weight paid repeatedly.
    """

    id: int
    name: str
    latitude: float
    longitude: float
    city: str | None = None
    state: str | None = None

    available_trucks: int
    accepts_dispatch: bool
    status: StationStatus
    is_suitable: bool


class StationMapResponse(CamelModel):
    stations: list[StationMarker] = Field(default_factory=list)

    total: int = Field(description="Stations inside the viewport")
    returned: int = Field(description="How many were sent")
    truncated: bool = Field(
        description="True when more stations are in view than were returned, so "
        "the map can say so rather than quietly showing a partial picture"
    )
