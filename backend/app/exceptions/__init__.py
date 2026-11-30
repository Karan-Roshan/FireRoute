"""Custom exceptions and the handlers that render them."""

from app.exceptions.api_exceptions import (
    AddressNotFoundError,
    ApiError,
    BadRequestError,
    ConflictError,
    NoReachableStationError,
    NoStationsFoundError,
    NoSuitableStationError,
    ResourceNotFoundError,
    ServiceUnavailableError,
)
from app.exceptions.handlers import register_exception_handlers

__all__ = [
    "ApiError",
    "AddressNotFoundError",
    "BadRequestError",
    "ConflictError",
    "NoStationsFoundError",
    "NoReachableStationError",
    "NoSuitableStationError",
    "ResourceNotFoundError",
    "ServiceUnavailableError",
    "register_exception_handlers",
]
