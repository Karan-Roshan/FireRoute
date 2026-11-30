"""ORM models.

Imported here so that `Base.metadata` knows every table before
`create_all` runs, and so relationship strings resolve.
"""

from app.models.base import Base, TimestampMixin
from app.models.fire_station import FireStation, StationCapacity, StationRating

__all__ = [
    "Base",
    "TimestampMixin",
    "FireStation",
    "StationCapacity",
    "StationRating",
]
