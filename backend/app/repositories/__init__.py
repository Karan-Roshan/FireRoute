"""Persistence layer.

Repositories own SQL and nothing else; any decision belongs in `app.services`.

Bounding-box queries here are deliberately coarse index-backed pre-filters.
Precise distance ranking belongs in `app.algorithms`, so it stays testable and
independent of the database.
"""

from app.repositories.base import BaseRepository
from app.repositories.fire_station_repository import FireStationRepository

__all__ = [
    "BaseRepository",
    "FireStationRepository",
]
