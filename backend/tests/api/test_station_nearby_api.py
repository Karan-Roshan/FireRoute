"""The nearby-station search, and the rating architecture behind it."""

import pytest

from app.models.enums import RatingSource
from app.models.fire_station import FireStation
from app.services.rating_service import (
    ManualRatingProvider,
    RatingProvider,
    RatingService,
    RatingSnapshot,
)
from tests.helpers import seed_stations

BASE = "/api/v1/fire-stations/nearby"

# The endpoint caps the radius: beyond this a road fire truck is not a realistic
# option, and the query would scan the whole national table for no benefit.
MAX_RADIUS = 200

# MG Road, Bengaluru — the sample dataset clusters several stations here.
BENGALURU = {"latitude": 12.9716, "longitude": 77.5946}


@pytest.fixture
def seeded(db):
    seed_stations(db)
    return db


def search(client, **params) -> dict:
    response = client.get(BASE, params={**BENGALURU, **params})
    assert response.status_code == 200, response.text
    return response.json()["data"]


class TestNearbySearch:
    def test_returns_stations_within_the_radius(self, client, seeded):
        data = search(client, radius=15)

        assert data["total"] > 0
        assert data["stations"]
        for station in data["stations"]:
            assert station["straightLineKm"] <= 15

    def test_ordered_by_distance(self, client, seeded):
        distances = [h["straightLineKm"] for h in search(client, radius=40)["stations"]]

        assert distances == sorted(distances)

    def test_a_wider_radius_finds_more(self, client, seeded):
        near = search(client, radius=5)["total"]
        far = search(client, radius=50)["total"]

        assert far > near

    def test_a_tiny_radius_finds_nothing_without_failing(self, client, seeded):
        data = search(client, radius=0.05)

        assert data["total"] == 0
        assert data["stations"] == []

    def test_returns_the_permanent_directory_fields(self, client, seeded):
        station = search(client, radius=20)["stations"][0]

        for field in (
            "stationId",
            "stationName",
            "stationType",
            "address",
            "city",
            "district",
            "state",
            "pincode",
            "latitude",
            "longitude",
            "dataSource",
        ):
            assert field in station
        assert station["state"] == "Karnataka"
        assert station["dataSource"]

    def test_returns_the_application_owned_emergency_fields(self, client, seeded):
        station = search(client, radius=20)["stations"][0]

        for field in (
            "acceptsDispatch",
            "availableTrucks",
            "stationStatus",
        ):
            assert field in station

    def test_says_the_ordering_is_not_the_dispatch_decision(self, client, seeded):
        """Straight-line distance shortlists; it must not be mistaken for the route."""
        data = search(client, radius=20)

        assert "Dijkstra" in data["rankingNote"] or "A*" in data["rankingNote"]
        assert "route" in data["rankingNote"].lower()


class TestFilters:
    def test_emergency_required_excludes_closed_and_bedless_stations(self, client, seeded):
        everything = search(client, radius=60)
        emergency_only = search(client, radius=60, dispatchableOnly=True)

        assert emergency_only["total"] < everything["total"]
        for station in emergency_only["stations"]:
            assert station["acceptsDispatch"] is True
            assert station["stationStatus"] == "ACTIVE"
            assert station["availableTrucks"] > 0

    def test_minimum_rating_excludes_lower_and_unrated_stations(self, client, seeded):
        data = search(client, radius=60, minimumRating=4.2)

        assert data["stations"]
        for station in data["stations"]:
            # An unrated station cannot satisfy a minimum, so none appear.
            assert station["rating"] is not None
            assert station["rating"]["rating"] >= 4.2

    def test_a_rating_carries_its_source(self, client, seeded):
        rated = [h for h in search(client, radius=60)["stations"] if h["rating"]]

        assert rated
        for station in rated:
            assert station["rating"]["source"] in {s.value for s in RatingSource}

    def test_state_filter(self, client, seeded):
        data = search(client, radius=200, state="Karnataka")

        assert data["stations"]
        assert all(h["state"] == "Karnataka" for h in data["stations"])

    def test_city_filter_is_case_insensitive(self, client, seeded):
        lower = search(client, radius=200, city="bengaluru")["total"]
        proper = search(client, radius=200, city="Bengaluru")["total"]

        assert lower == proper > 0

    def test_filters_combine(self, client, seeded):
        both = search(client, radius=200, dispatchableOnly=True, minimumRating=4.0)

        for station in both["stations"]:
            assert station["acceptsDispatch"] is True
            assert station["rating"]["rating"] >= 4.0


class TestPagination:
    def test_pages_do_not_overlap(self, client, seeded):
        first = search(client, radius=MAX_RADIUS, pageSize=2, page=1)
        second = search(client, radius=MAX_RADIUS, pageSize=2, page=2)

        first_ids = {h["stationId"] for h in first["stations"]}
        second_ids = {h["stationId"] for h in second["stations"]}

        assert first_ids and second_ids
        assert not (first_ids & second_ids)

    def test_total_is_the_same_on_every_page(self, client, seeded):
        """The count must describe the whole result, not the page."""
        first = search(client, radius=MAX_RADIUS, pageSize=2, page=1)
        second = search(client, radius=MAX_RADIUS, pageSize=2, page=2)

        assert first["total"] == second["total"]
        assert first["totalPages"] == second["totalPages"]

    def test_page_size_is_respected(self, client, seeded):
        data = search(client, radius=MAX_RADIUS, pageSize=2)

        assert len(data["stations"]) <= 2
        assert data["pageSize"] == 2

    def test_has_next_is_accurate(self, client, seeded):
        data = search(client, radius=MAX_RADIUS, pageSize=2, page=1)
        assert data["hasNext"] is (data["totalPages"] > 1)

        last = search(client, radius=MAX_RADIUS, pageSize=2, page=data["totalPages"])
        assert last["hasNext"] is False

    def test_walking_every_page_yields_each_station_once(self, client, seeded):
        page_size = 2
        first = search(client, radius=MAX_RADIUS, pageSize=page_size, page=1)

        seen = []
        for page in range(1, first["totalPages"] + 1):
            seen.extend(
                h["stationId"]
                for h in search(client, radius=MAX_RADIUS, pageSize=page_size, page=page)[
                    "stations"
                ]
            )

        assert len(seen) == len(set(seen)) == first["total"]


class TestValidation:
    @pytest.mark.parametrize(
        "params",
        [
            {"latitude": 91.0, "longitude": 77.0},
            {"latitude": 12.0, "longitude": 181.0},
            {"latitude": 12.9, "longitude": 77.5, "radius": 0},
            {"latitude": 12.9, "longitude": 77.5, "radius": 5000},
            {"latitude": 12.9, "longitude": 77.5, "minimumRating": 6},
            {"latitude": 12.9, "longitude": 77.5, "pageSize": 500},
            {"latitude": 12.9, "longitude": 77.5, "page": 0},
        ],
    )
    def test_rejects_bad_parameters(self, client, seeded, params):
        assert client.get(BASE, params=params).status_code == 422

    def test_location_is_required(self, client, seeded):
        assert client.get(BASE).status_code == 422


class NonStorableProvider(RatingProvider):
    """Stands in for a provider whose terms forbid persistence."""

    source = RatingSource.PARTNER_API
    may_persist = False

    def __init__(self, value: float = 4.7):
        self.value = value
        self.calls = 0

    def fetch(self, station: FireStation) -> RatingSnapshot | None:
        self.calls += 1
        return RatingSnapshot(rating=self.value, review_count=99, source=self.source)


class TestRatingTerms:
    def test_a_storable_provider_is_written_to_the_database(self, db, seeded):
        from app.repositories.fire_station_repository import FireStationRepository

        station = FireStationRepository(db).list_all()[0]
        provider = ManualRatingProvider()
        provider.set(station.id, 4.1, review_count=12)

        written = RatingService(db, [provider]).refresh([station])

        assert written == 1
        assert RatingService(db).stored_rating(station.id).rating == pytest.approx(4.1)

    def test_a_non_storable_provider_is_never_written(self, db, seeded):
        """The architectural guarantee.

        Google Maps Platform forbids storing Places content, ratings included.
        A provider that declares `may_persist = False` must never reach the
        database, however it is used.
        """
        from app.repositories.fire_station_repository import FireStationRepository

        station = next(h for h in FireStationRepository(db).list_all() if not h.ratings)
        provider = NonStorableProvider()
        service = RatingService(db, [provider])

        written = service.refresh([station])

        assert written == 0
        assert service.stored_rating(station.id) is None

    def test_a_non_storable_provider_is_still_served_at_read_time(self, db, seeded):
        from app.repositories.fire_station_repository import FireStationRepository

        station = next(h for h in FireStationRepository(db).list_all() if not h.ratings)
        provider = NonStorableProvider(4.7)
        service = RatingService(db, [provider])

        snapshot = service.rating_for(station)

        assert snapshot is not None
        assert snapshot.rating == pytest.approx(4.7)
        # Displayed, but not stored.
        assert service.stored_rating(station.id) is None

    def test_live_ratings_are_cached_in_memory_not_on_disk(self, db, seeded):
        from app.repositories.fire_station_repository import FireStationRepository

        station = next(h for h in FireStationRepository(db).list_all() if not h.ratings)
        provider = NonStorableProvider()
        service = RatingService(db, [provider])

        service.rating_for(station)
        service.rating_for(station)

        assert provider.calls == 1
        assert service.stored_rating(station.id) is None

    def test_providers_default_to_not_persistable(self):
        """The safe default: a provider that has not said it may be stored is not."""
        assert RatingProvider.may_persist is False

    def test_a_rating_outside_the_scale_is_rejected(self):
        with pytest.raises(ValueError, match="outside"):
            RatingSnapshot(rating=7.0, review_count=1, source=RatingSource.MANUAL)

    def test_one_row_per_source(self, db, seeded):
        from app.repositories.fire_station_repository import FireStationRepository

        station = FireStationRepository(db).list_all()[0]
        service = RatingService(db)

        service.record(station.id, RatingSnapshot(3.0, 5, RatingSource.MANUAL))
        service.record(station.id, RatingSnapshot(4.0, 9, RatingSource.MANUAL))
        service.record(station.id, RatingSnapshot(4.8, 2, RatingSource.GOVERNMENT_SURVEY))

        db.expire_all()
        reloaded = FireStationRepository(db).get(station.id)
        sources = [r.rating_source for r in reloaded.ratings]

        # The manual rating was updated, not duplicated.
        assert sources.count(RatingSource.MANUAL) == 1
        assert RatingSource.GOVERNMENT_SURVEY in sources
