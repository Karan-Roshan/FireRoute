"""Station request and response schemas."""

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import StationStatus, UnmetRequirement
from app.schemas.location import Latitude, Longitude


class StationRequest(BaseModel):
    """Full station payload, used by POST and PUT.

    PUT replaces the whole record, so every field is required; partial edits go
    through `StationAvailabilityUpdate` instead.
    """

    name: str = Field(min_length=1, max_length=150)
    address: str = Field(min_length=1, max_length=255)
    latitude: Latitude
    longitude: Longitude

    total_trucks: int = Field(ge=0)
    available_trucks: int = Field(ge=0)

    accepts_dispatch: bool = Field(
        default=True,
        description="Whether the station runs an dispatch service at all. "
        "A station without one is never a dispatch candidate, however many "
        "trucks it has free.",
    )
    status: StationStatus

    @model_validator(mode="after")
    def _check_truck_counts(self) -> "StationRequest":
        """Cross-field rule: truck counts must nest correctly.

        Field-level constraints cannot express this, and catching it here keeps
        an impossible capacity out of the database entirely.
        """
        if self.available_trucks > self.total_trucks:
            raise ValueError("Available trucks cannot exceed total trucks")
        return self


class StationAvailabilityUpdate(BaseModel):
    """Partial payload for the availability PATCH.

    Every field is optional, so station staff can push a single changed number
    without restating the whole record. `None` means "leave as is", which is why
    the truck-count rules are checked in the service against the stored values -
    a partial payload cannot validate itself.
    """

    model_config = ConfigDict(extra="forbid")

    available_trucks: int | None = Field(default=None, ge=0)
    accepts_dispatch: bool | None = None
    status: StationStatus | None = None

    @model_validator(mode="after")
    def _at_least_one_field(self) -> "StationAvailabilityUpdate":
        """Reject an empty body rather than silently doing nothing."""
        if not self.model_fields_set:
            raise ValueError("Provide at least one field to update")
        return self


class UnmetRequirementResponse(BaseModel):
    """One reason a station cannot take the emergency.

    The code is for logic and styling, the message for display, so the frontend
    never has to hard-code English strings.
    """

    code: UnmetRequirement
    message: str

    @classmethod
    def from_requirement(cls, requirement: UnmetRequirement) -> "UnmetRequirementResponse":
        return cls(code=requirement, message=requirement.message)


class StationResponse(BaseModel):
    """Public view of a station, including the capacity figures the
    page shows when the driver chooses a destination.

    `is_suitable` and `unmet_requirements` are filled by the list and detail
    endpoints so the page can show suitable and unsuitable stations together,
    with the reason attached to each rejection. `distance_km` is present only
    once routing supplies it.
    """

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    address: str
    latitude: float
    longitude: float
    total_trucks: int
    available_trucks: int
    accepts_dispatch: bool = True
    status: StationStatus

    is_suitable: bool | None = None
    unmet_requirements: list[UnmetRequirementResponse] = Field(default_factory=list)
    distance_km: float | None = None


class StationListResponse(BaseModel):
    """Stations plus the counts the page header shows.

    The totals are computed server-side so the UI does not have to re-derive
    them, and stay correct if paging is added later.
    """

    total: int
    suitable_count: int
    unsuitable_count: int
    stations: list[StationResponse]
