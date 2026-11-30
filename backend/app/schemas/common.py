"""Response envelopes shared by every endpoint."""

from datetime import UTC, datetime
from typing import Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


def _now() -> datetime:
    return datetime.now(UTC)


class ApiResponse(BaseModel, Generic[T]):
    """Envelope returned by every successful endpoint, so the frontend can rely
    on one predictable shape regardless of which resource it called.
    """

    success: bool = True
    message: str = "Request successful"
    data: T | None = None
    timestamp: datetime = Field(default_factory=_now)

    @classmethod
    def ok(cls, data: T, message: str = "Request successful") -> "ApiResponse[T]":
        return cls(success=True, message=message, data=data)


class ErrorResponse(BaseModel):
    """Envelope returned for every failed request.

    Produced centrally by the exception handlers, so no route has to format
    errors itself.
    """

    success: bool = False
    status: int
    error: str
    code: str = "INTERNAL_ERROR"
    """Stable identifier for the failure, for clients to branch on."""

    message: str
    path: str
    field_errors: dict[str, str] | None = Field(default=None, alias="fieldErrors")
    details: dict | None = None
    """Structured context a message cannot carry - which stations were rejected, say."""

    timestamp: datetime = Field(default_factory=_now)

    model_config = {"populate_by_name": True}
