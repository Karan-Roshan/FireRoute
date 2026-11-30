"""Health-check payload."""

from pydantic import BaseModel

UP = "UP"
DOWN = "DOWN"


class HealthResponse(BaseModel):
    """Status of the service and its dependencies.

    `status` is UP only when the service and everything it needs are reachable.
    """

    service: str
    status: str
    database: str
    profile: str
    version: str
    uptime: str
