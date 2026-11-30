"""Enumerations shared by models, schemas and algorithms.

All are stored as strings in the database, so the tables stay readable and
reordering a member cannot corrupt existing rows.
"""

from enum import StrEnum


class StationStatus(StrEnum):
    """Whether a station can currently send a truck."""

    ACTIVE = "ACTIVE"
    """Open and taking dispatches."""

    FULL = "FULL"
    """Open, but every truck is already out."""

    INACTIVE = "INACTIVE"
    """Not taking dispatches (closed, or temporarily out of service)."""


class EmergencyPriority(StrEnum):
    """Priority level of an emergency.

    `weight` orders emergencies when several compete for the same fire truck -
    lower is more urgent, matching standard priority numbering, so
    sorting ascending puts the most critical case first.
    """

    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"

    @property
    def weight(self) -> int:
        return _PRIORITY_WEIGHTS[self]


_PRIORITY_WEIGHTS = {
    EmergencyPriority.CRITICAL: 1,
    EmergencyPriority.HIGH: 2,
    EmergencyPriority.MEDIUM: 3,
    EmergencyPriority.LOW: 4,
}


class AlgorithmType(StrEnum):
    """Which algorithm produced a stored route.

    Recording it lets results be compared once more than one is implemented,
    and makes an old route traceable to the logic that created it.
    """

    HAVERSINE = "HAVERSINE"
    """Great-circle straight-line distance; the baseline, no road network."""

    DIJKSTRA = "DIJKSTRA"
    A_STAR = "A_STAR"


class StationType(StrEnum):
    """Who runs a fire station."""

    GOVERNMENT = "GOVERNMENT"
    """A state or city fire and emergency service."""

    AIRPORT = "AIRPORT"
    """An airport's own fire and rescue service."""

    INDUSTRIAL = "INDUSTRIAL"
    """Run for an industrial site, e.g. by the CISF at a plant."""

    MILITARY = "MILITARY"
    PRIVATE = "PRIVATE"
    UNKNOWN = "UNKNOWN"
    """Source records often leave the operator blank; it is kept rather than guessed."""


class RatingSource(StrEnum):
    """Where a rating came from.

    Recorded per rating because providers differ in what they permit: some allow
    a value to be stored, others only to be displayed at query time. See
    `app.services.rating_service`.
    """

    MANUAL = "MANUAL"
    """Entered by an operator of this system."""

    GOVERNMENT_SURVEY = "GOVERNMENT_SURVEY"
    """Published quality scores, e.g. state fire service audits."""

    INTERNAL = "INTERNAL"
    """Derived from this application's own completed trips."""

    PARTNER_API = "PARTNER_API"
    """A licensed third-party provider whose terms permit storage."""


class UnmetRequirement(StrEnum):
    """Why a station cannot take an emergency.

    Returned alongside the suitability flag so the single page can explain a
    rejection instead of silently hiding the station - a dispatcher needs to
    see that the nearest station was skipped for lack of a free truck, not just
    that it vanished from the list.
    """

    STATION_CLOSED = "STATION_CLOSED"
    NOT_ACCEPTING_DISPATCH = "NOT_ACCEPTING_DISPATCH"
    NO_TRUCKS_AVAILABLE = "NO_TRUCKS_AVAILABLE"

    @property
    def message(self) -> str:
        """Human-readable text for the UI."""
        return _UNMET_MESSAGES[self]


_UNMET_MESSAGES = {
    UnmetRequirement.STATION_CLOSED: "Station closed",
    UnmetRequirement.NOT_ACCEPTING_DISPATCH: "Not responding to emergencies",
    UnmetRequirement.NO_TRUCKS_AVAILABLE: "No fire trucks available",
}
