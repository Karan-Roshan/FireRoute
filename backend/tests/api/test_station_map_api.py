"""Station markers for a map viewport.

A rectangle, not a radius: `/fire-stations/nearby` answers a dispatch question, this
answers a browsing one, and they differ in shape, size and payload.
"""

import pytest

from tests.helpers import seed_stations

BASE = "/api/v1/fire-stations/map"

# Boxes over the sample dataset.
ALL_INDIA = {"minLatitude": 6, "maxLatitude": 38, "minLongitude": 68, "maxLongitude": 98}
BENGALURU = {"minLatitude": 12.8, "maxLatitude": 13.2, "minLongitude": 77.4, "maxLongitude": 77.8}
DELHI = {"minLatitude": 28.4, "maxLatitude": 28.8, "minLongitude": 76.9, "maxLongitude": 77.4}
OCEAN = {"minLatitude": 5, "maxLatitude": 8, "minLongitude": 60, "maxLongitude": 65}


@pytest.fixture
def seeded(db):
    seed_stations(db)
    return db


def view(client, box, **extra) -> dict:
    response = client.get(BASE, params={**box, **extra})
    assert response.status_code == 200, response.text
    return response.json()["data"]


class TestViewport:
    def test_returns_every_station_in_the_box(self, client, seeded):
        data = view(client, ALL_INDIA)

        assert data["total"] == data["returned"] > 20
        assert data["truncated"] is False

    def test_a_smaller_box_returns_fewer(self, client, seeded):
        national = view(client, ALL_INDIA)["total"]
        city = view(client, BENGALURU)["total"]

        assert 0 < city < national

    def test_stations_returned_are_inside_the_box(self, client, seeded):
        data = view(client, BENGALURU)

        assert data["stations"]
        for station in data["stations"]:
            assert BENGALURU["minLatitude"] <= station["latitude"] <= BENGALURU["maxLatitude"]
            assert BENGALURU["minLongitude"] <= station["longitude"] <= BENGALURU["maxLongitude"]

    def test_panning_to_another_city_returns_that_city(self, client, seeded):
        bengaluru = {h["id"] for h in view(client, BENGALURU)["stations"]}
        delhi = {h["id"] for h in view(client, DELHI)["stations"]}

        assert bengaluru and delhi
        # Two different parts of the country share no stations.
        assert not (bengaluru & delhi)

    def test_an_empty_box_is_not_an_error(self, client, seeded):
        data = view(client, OCEAN)

        assert data["total"] == 0
        assert data["stations"] == []

    def test_markers_carry_what_a_pin_needs(self, client, seeded):
        station = view(client, BENGALURU)["stations"][0]

        for field in (
            "id",
            "name",
            "latitude",
            "longitude",
            "city",
            "state",
            "availableTrucks",
            "acceptsDispatch",
            "status",
            "isSuitable",
        ):
            assert field in station

    def test_markers_stay_lightweight(self, client, seeded):
        """Refetched on every pan, so anything a pin does not need is weight
        paid over and over."""
        station = view(client, BENGALURU)["stations"][0]

        # Fields the dispatch view carries but a marker has no use for.
        for field in ("address", "pincode", "phone", "website", "dataSource", "rating"):
            assert field not in station

    def test_suitability_is_precomputed(self, client, seeded):
        stations = view(client, BENGALURU)["stations"]

        # The map colours pins by this, so the rule stays server-side.
        assert any(h["isSuitable"] for h in stations)
        assert any(not h["isSuitable"] for h in stations)


class TestLimits:
    def test_the_limit_is_respected_and_reported(self, client, seeded):
        data = view(client, ALL_INDIA, limit=3)

        assert data["returned"] == 3
        assert data["total"] > 3
        # The map says so rather than quietly showing a partial picture.
        assert data["truncated"] is True

    def test_inverted_bounds_are_corrected_rather_than_rejected(self, client, seeded):
        """A drag across the antimeridian, or simply swapped inputs."""
        inverted = {
            "minLatitude": 13.2,
            "maxLatitude": 12.8,
            "minLongitude": 77.8,
            "maxLongitude": 77.4,
        }

        assert view(client, inverted)["total"] == view(client, BENGALURU)["total"]

    @pytest.mark.parametrize(
        "box",
        [
            {"minLatitude": -91, "maxLatitude": 13, "minLongitude": 77, "maxLongitude": 78},
            {"minLatitude": 12, "maxLatitude": 13, "minLongitude": 77, "maxLongitude": 181},
        ],
    )
    def test_rejects_impossible_coordinates(self, client, seeded, box):
        assert client.get(BASE, params=box).status_code == 422

    def test_bounds_are_required(self, client, seeded):
        assert client.get(BASE).status_code == 422

    def test_rejects_an_oversized_limit(self, client, seeded):
        assert client.get(BASE, params={**ALL_INDIA, "limit": 5000}).status_code == 422
