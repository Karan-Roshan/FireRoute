"""Exceptions this application raises deliberately.

Carrying the status code on the exception lets the handlers map it to a
response without a chain of isinstance checks.
"""

from http import HTTPStatus


class ApiError(Exception):
    """Base type for every deliberate failure.

    Carries a stable `code` alongside the human message so a client can branch
    on the failure without matching English text, and optional `details` for
    structured context - the stations that were ruled out, say, which a plain
    message cannot carry.
    """

    status_code: int = HTTPStatus.INTERNAL_SERVER_ERROR
    code: str = "INTERNAL_ERROR"

    def __init__(
        self,
        message: str,
        status_code: int | None = None,
        *,
        code: str | None = None,
        details: dict | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.details = details
        if status_code is not None:
            self.status_code = status_code
        if code is not None:
            self.code = code


class ResourceNotFoundError(ApiError):
    """A requested record (station, fire truck, trip...) does not exist."""

    status_code = HTTPStatus.NOT_FOUND
    code = "RESOURCE_NOT_FOUND"

    def __init__(self, resource: str, entity_id: object | None = None) -> None:
        message = (
            f"{resource} not found with id: {entity_id}" if entity_id is not None else resource
        )
        super().__init__(message)


class BadRequestError(ApiError):
    """The caller sent semantically invalid input."""

    status_code = HTTPStatus.BAD_REQUEST
    code = "BAD_REQUEST"


class ConflictError(ApiError):
    """The request collides with existing state, e.g. a duplicate vehicle number."""

    status_code = HTTPStatus.CONFLICT
    code = "CONFLICT"


class AddressNotFoundError(ApiError):
    """The geocoder ran, but no place matched the address.

    Distinct from `ServiceUnavailableError`: the caller should correct the
    address, not retry.
    """

    status_code = HTTPStatus.NOT_FOUND
    code = "ADDRESS_NOT_FOUND"


class ServiceUnavailableError(ApiError):
    """A dependency the request needs is unreachable - the database, or later
    the external map provider.
    """

    status_code = HTTPStatus.SERVICE_UNAVAILABLE
    code = "SERVICE_UNAVAILABLE"


class NoStationsFoundError(ApiError):
    """Nothing at all within the search radius.

    Distinct from having stations that are all unsuitable: the fix here is to
    widen the radius or correct the location, not to free up a truck.
    """

    status_code = HTTPStatus.NOT_FOUND
    code = "NO_STATIONS_IN_RANGE"


class NoSuitableStationError(ApiError):
    """Stations were found, but every one failed the filter.

    Carries the rejections in `details` so the caller can show which stations
    were ruled out and why, rather than only that none qualified.
    """

    status_code = HTTPStatus.CONFLICT
    code = "NO_SUITABLE_STATION"


class NoReachableStationError(ApiError):
    """Suitable stations exist, but the road network reaches none of them."""

    status_code = HTTPStatus.CONFLICT
    code = "NO_REACHABLE_STATION"
