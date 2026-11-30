"""Fire station data, loaded on startup so the dispatcher has somewhere to send.

The stations live in `app/db/data/fire_stations/fire_stations_<city>.json` - one file per
city, every file loaded - one document per station in a MongoDB-style shape
(GeoJSON `location`, longitude first).

They are stored in the existing destination tables - `stations` for the fixed
facts, `station_capacity` for live capacity, `station_ratings` for the
rating - so the ranking, routing and map code runs unchanged. Capacity maps as:

* `totalFireTrucks`      -> `total_trucks`
* `availableFireTrucks`  -> `available_trucks`
  (`available_trucks > 0` is what makes a destination eligible)
* `status` ACTIVE / FULL -> as given; anything else -> INACTIVE (ruled out)

The source does not publish truck counts yet. Where a count is null the station
is credited with `DEFAULT_FIRE_TRUCKS`, so an open station can still be
dispatched to; the real figure can be edited in the availability panel.
"""

import json
import logging
import re
from pathlib import Path

from sqlalchemy.orm import Session

from app.models.enums import RatingSource, StationStatus, StationType
from app.models.fire_station import FireStation
from app.repositories.fire_station_repository import FireStationRepository
from app.services.rating_service import RatingService, RatingSnapshot

logger = logging.getLogger(__name__)

FIRE_STATIONS_DIR = Path(__file__).resolve().parent / "data" / "fire_stations"
FIRE_STATIONS_FILE = FIRE_STATIONS_DIR / "fire_stations_gurugram.json"


def bundled_fire_station_files() -> list[Path]:
    """Every city's station file, in a stable order."""
    return sorted(FIRE_STATIONS_DIR.glob("fire_stations_*.json"))


FIRE_STATION_SOURCE = "fire-stations"

# Credited when the source leaves a truck count null.
DEFAULT_FIRE_TRUCKS = 1

_PINCODE = re.compile(r"\b(\d{6})\b")


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def _station_type(operator: str | None) -> StationType:
    """Who runs the station, from the source's free-text operator."""
    text = (operator or "").lower()
    if "airport" in text:
        return StationType.AIRPORT
    if "cisf" in text or "industrial" in text:
        return StationType.INDUSTRIAL
    return StationType.GOVERNMENT


def _station_to_station(doc: dict) -> FireStation:
    longitude, latitude = doc["location"]["coordinates"]
    total = doc.get("totalFireTrucks")
    available = doc.get("availableFireTrucks")
    total = DEFAULT_FIRE_TRUCKS if total is None else total
    available = total if available is None else available

    pincode = _PINCODE.search(doc.get("address") or "")

    return FireStation(
        name=doc["name"],
        station_type=_station_type(doc.get("operator")),
        address=doc.get("address") or "",
        city=doc.get("city"),
        district=doc.get("district"),
        state=doc.get("state"),
        pincode=pincode.group(1) if pincode else None,
        latitude=latitude,
        longitude=longitude,
        phone=doc.get("phone"),
        data_source=FIRE_STATION_SOURCE,
        source_reference=_slug(doc["name"]),
        accepts_dispatch=True,
        total_trucks=total,
        available_trucks=available,
        # ACTIVE and FULL are taken as given; anything else is treated as
        # closed, so an unknown status can never make a station dispatchable.
        status=StationStatus.__members__.get(
            (doc.get("status") or "").upper(), StationStatus.INACTIVE
        ),
    )


def load_fire_stations(path: Path = FIRE_STATIONS_FILE) -> list[dict]:
    """Read the station documents from disk."""
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def seed_fire_stations(db: Session, path: Path | None = None) -> int:
    """Load the fire stations into an empty destination table.

    Writes only when the table is empty, so a restart never duplicates rows or
    overwrites capacity edited in the app. Returns how many stations were added.

    `path` loads one file; by default every bundled city file is loaded.
    """
    repository = FireStationRepository(db)
    if repository.count() > 0:
        logger.debug("Destinations already present; skipping fire station data")
        return 0

    paths = [path] if path is not None else bundled_fire_station_files()
    existing = [p for p in paths if p.exists()]
    for missing in set(paths) - set(existing):
        logger.warning("Fire station data not found at %s; skipping", missing)
    if not existing:
        return 0

    docs = [doc for p in existing for doc in load_fire_stations(p)]
    return add_fire_stations(db, docs)


def add_fire_stations(db: Session, docs: list[dict]) -> int:
    """Insert station documents, with their ratings. Returns how many were added."""
    repository = FireStationRepository(db)
    stations = [_station_to_station(doc) for doc in docs]
    repository.add_all(stations)
    db.commit()

    ratings = RatingService(db)
    for doc, station in zip(docs, stations, strict=False):
        if doc.get("rating") is not None:
            ratings.record(
                station.id,
                RatingSnapshot(
                    rating=doc["rating"],
                    review_count=doc.get("reviewCount") or 0,
                    source=RatingSource.MANUAL,
                ),
            )

    db.expire_all()
    logger.info("Seeded %d fire stations", len(stations))
    return len(stations)
