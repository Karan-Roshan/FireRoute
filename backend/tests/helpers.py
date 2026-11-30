"""Test data shared across the suite."""

from pathlib import Path

from sqlalchemy.orm import Session

from app.db.seed import seed_fire_stations

# A fixed set of stations for the tests: seven around Bengaluru (one closed, one
# with no truck free) plus single stations in other cities, so radius, map and
# ranking tests have something real to separate. Kept apart from the bundled
# city files, which change whenever stations are added.
TEST_STATIONS = Path(__file__).resolve().parent / "data" / "fire_stations_test.json"


def seed_stations(db: Session) -> int:
    """Load the fixed test stations into an empty database."""
    return seed_fire_stations(db, TEST_STATIONS)
