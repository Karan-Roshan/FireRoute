"""Fire station data: loads the bundled stations, maps them, and is safe to re-run."""

import json

from app.db.seed import (
    DEFAULT_FIRE_TRUCKS,
    FIRE_STATION_SOURCE,
    FIRE_STATIONS_FILE,
    bundled_fire_station_files,
    seed_fire_stations,
)
from app.models.enums import StationStatus
from app.repositories.fire_station_repository import FireStationRepository


def test_loads_every_bundled_station_once(db):
    files = bundled_fire_station_files()
    assert len(files) >= 2, "expected one file per city"
    expected = sum(len(json.loads(f.read_text(encoding="utf-8"))) for f in files)

    assert seed_fire_stations(db) == expected
    assert FireStationRepository(db).count() == expected

    # A restart must not duplicate rows.
    assert seed_fire_stations(db) == 0
    assert FireStationRepository(db).count() == expected


def test_maps_location_capacity_and_rating(db):
    seed_fire_stations(db)

    station = next(
        s for s in FireStationRepository(db).list_all() if s.name == "Fire Station Manesar"
    )
    # GeoJSON is [longitude, latitude].
    assert station.latitude == 28.3756262
    assert station.longitude == 76.8936207
    assert station.phone == "+91 124 229 2101"
    assert station.pincode == "122503"
    assert station.data_source == FIRE_STATION_SOURCE
    assert station.status is StationStatus.ACTIVE
    # Truck counts come from the source file; the default applies only to a
    # station whose counts are null there.
    source = next(
        doc
        for doc in json.loads(FIRE_STATIONS_FILE.read_text(encoding="utf-8"))
        if doc["name"] == "Fire Station Manesar"
    )
    total = source["totalFireTrucks"]
    available = source["availableFireTrucks"]
    assert station.total_trucks == (DEFAULT_FIRE_TRUCKS if total is None else total)
    assert station.available_trucks == (station.total_trucks if available is None else available)
    assert station.is_suitable()
    assert station.rating == 4.7


def test_known_truck_counts_and_closed_status_are_respected(db, tmp_path):
    source = tmp_path / "stations.json"
    source.write_text(
        json.dumps(
            [
                {
                    "name": "Closed Station",
                    "address": "Somewhere 122001",
                    "location": {"type": "Point", "coordinates": [77.0, 28.4]},
                    "status": "CLOSED",
                    "totalFireTrucks": 3,
                    "availableFireTrucks": 0,
                },
            ]
        )
    )

    seed_fire_stations(db, source)

    station = FireStationRepository(db).list_all()[0]
    assert station.total_trucks == 3
    assert station.available_trucks == 0
    assert station.status is StationStatus.INACTIVE
    assert not station.is_suitable()
