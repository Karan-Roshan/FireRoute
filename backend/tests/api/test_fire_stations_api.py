"""Station endpoints, end to end through the HTTP layer."""

import pytest

from tests.helpers import seed_stations

BASE = "/api/v1/fire-stations"


@pytest.fixture
def seeded(db):
    seed_stations(db)
    return db


def payload(**overrides) -> dict:
    base = {
        "name": "New General Station",
        "address": "10 Test Road, Bengaluru 560001",
        "latitude": 12.9800,
        "longitude": 77.6000,
        "total_trucks": 200,
        "available_trucks": 10,
        "status": "ACTIVE",
    }
    return {**base, **overrides}


class TestListStations:
    def test_returns_every_station_with_counts(self, client, seeded):
        body = client.get(BASE).json()

        assert body["success"] is True
        data = body["data"]
        # The seed imports a national sample, so counts are asserted as
        # relationships rather than as numbers that change with the dataset.
        assert data["total"] == len(data["stations"]) > 20
        assert data["suitable_count"] + data["unsuitable_count"] == data["total"]
        assert data["suitable_count"] > 0
        assert data["unsuitable_count"] > 0

    def test_unsuitable_stations_are_returned_with_reasons(self, client, seeded):
        stations = client.get(BASE).json()["data"]["stations"]

        unsuitable = [h for h in stations if not h["is_suitable"]]
        assert unsuitable
        # The page must be able to explain every rejection, not just hide it.
        for station in unsuitable:
            assert station["unmet_requirements"]
            for reason in station["unmet_requirements"]:
                assert reason["code"] and reason["message"]

        # The seeded FULL station has no available truck and is closed to
        # dispatches, so both reasons are reported - not just the first.
        full = next(h for h in stations if h["status"] == "FULL")
        codes = {r["code"] for r in full["unmet_requirements"]}
        assert {"STATION_CLOSED", "NO_TRUCKS_AVAILABLE"} <= codes

    def test_suitable_only_filters_but_keeps_the_true_counts(self, client, seeded):
        everything = client.get(BASE).json()["data"]
        data = client.get(BASE, params={"suitable_only": True}).json()["data"]

        assert len(data["stations"]) == everything["suitable_count"]
        assert all(h["is_suitable"] for h in data["stations"])
        # Totals still describe the whole set, not the filtered slice.
        assert data["total"] == everything["total"]
        assert data["unsuitable_count"] == everything["unsuitable_count"]

    def test_status_filter(self, client, seeded):
        data = client.get(BASE, params={"status": "INACTIVE"}).json()["data"]

        assert data["stations"]
        assert all(h["status"] == "INACTIVE" for h in data["stations"])


class TestGetStation:
    def test_returns_one_station(self, client, seeded):
        listed = client.get(BASE).json()["data"]["stations"][0]
        body = client.get(f"{BASE}/{listed['id']}").json()

        assert body["data"]["id"] == listed["id"]
        assert body["data"]["name"] == listed["name"]

    def test_missing_station_returns_404(self, client, seeded):
        response = client.get(f"{BASE}/9999")

        assert response.status_code == 404
        body = response.json()
        assert body["success"] is False
        assert "9999" in body["message"]

    def test_rejects_a_non_positive_id(self, client, seeded):
        assert client.get(f"{BASE}/0").status_code == 422


class TestCreateStation:
    def test_creates_and_returns_201(self, client, seeded):
        before = client.get(BASE).json()["data"]["total"]
        response = client.post(BASE, json=payload())

        assert response.status_code == 201
        data = response.json()["data"]
        assert data["id"] > 0
        assert data["name"] == "New General Station"
        assert client.get(BASE).json()["data"]["total"] == before + 1
        assert data["is_suitable"] is True

    def test_rejects_a_duplicate_name_and_address(self, client, seeded):
        client.post(BASE, json=payload())
        response = client.post(BASE, json=payload())

        assert response.status_code == 409
        assert response.json()["success"] is False

    def test_rejects_impossible_bed_counts(self, client, seeded):
        response = client.post(BASE, json=payload(total_trucks=10, available_trucks=500))

        assert response.status_code == 422
        assert "Available trucks cannot exceed total trucks" in str(response.json()["fieldErrors"])

    def test_rejects_out_of_range_coordinates(self, client, seeded):
        response = client.post(BASE, json=payload(latitude=95.0))

        assert response.status_code == 422
        assert "latitude" in response.json()["fieldErrors"]


class TestReplaceStation:
    def test_replaces_every_field(self, client, seeded):
        created = client.post(BASE, json=payload()).json()["data"]

        response = client.put(
            f"{BASE}/{created['id']}",
            json=payload(name="Renamed Station", total_trucks=300, available_trucks=25),
        )

        assert response.status_code == 200
        data = response.json()["data"]
        assert data["name"] == "Renamed Station"
        assert data["total_trucks"] == 300
        assert data["available_trucks"] == 25

    def test_missing_station_returns_404(self, client, seeded):
        assert client.put(f"{BASE}/9999", json=payload()).status_code == 404

    def test_rejects_a_name_and_address_taken_by_another_station(self, client, seeded):
        first = client.post(BASE, json=payload()).json()["data"]
        client.post(BASE, json=payload(name="Second Station", address="11 Other Road"))

        response = client.put(
            f"{BASE}/{first['id']}",
            json=payload(name="Second Station", address="11 Other Road"),
        )
        assert response.status_code == 409


class TestUpdateAvailability:
    def _first_active(self, client) -> dict:
        stations = client.get(BASE, params={"status": "ACTIVE"}).json()["data"]["stations"]
        return stations[0]

    def test_updates_only_the_fields_supplied(self, client, seeded):
        station = self._first_active(client)

        response = client.patch(
            f"{BASE}/{station['id']}/availability", json={"available_trucks": 3}
        )

        assert response.status_code == 200
        data = response.json()["data"]
        assert data["available_trucks"] == 3
        # Everything else is untouched.
        assert data["total_trucks"] == station["total_trucks"]
        assert data["name"] == station["name"]

    def test_dropping_emergency_beds_to_zero_makes_it_unsuitable(self, client, seeded):
        station = self._first_active(client)
        assert station["is_suitable"] is True

        data = client.patch(
            f"{BASE}/{station['id']}/availability", json={"available_trucks": 0}
        ).json()["data"]

        assert data["is_suitable"] is False
        assert "NO_TRUCKS_AVAILABLE" in {r["code"] for r in data["unmet_requirements"]}

    def test_closing_a_station_makes_it_unsuitable(self, client, seeded):
        station = self._first_active(client)

        data = client.patch(
            f"{BASE}/{station['id']}/availability", json={"status": "INACTIVE"}
        ).json()["data"]

        assert data["is_suitable"] is False
        assert "STATION_CLOSED" in {r["code"] for r in data["unmet_requirements"]}

    def test_rejects_emergency_beds_above_stored_total_beds(self, client, seeded):
        station = self._first_active(client)

        response = client.patch(
            f"{BASE}/{station['id']}/availability",
            json={"available_trucks": station["total_trucks"] + 1},
        )

        # The rule needs the stored value, so the service enforces it, not the schema.
        assert response.status_code == 400
        assert "cannot exceed total trucks" in response.json()["message"]

    def test_every_truck_can_be_made_available(self, client, seeded):
        station = self._first_active(client)

        response = client.patch(
            f"{BASE}/{station['id']}/availability",
            json={"available_trucks": station["total_trucks"]},
        )

        assert response.status_code == 200
        assert response.json()["data"]["available_trucks"] == station["total_trucks"]

    def test_rejects_an_empty_body(self, client, seeded):
        station = self._first_active(client)
        assert client.patch(f"{BASE}/{station['id']}/availability", json={}).status_code == 422

    def test_rejects_an_unknown_field(self, client, seeded):
        station = self._first_active(client)
        response = client.patch(f"{BASE}/{station['id']}/availability", json={"total_trucks": 5})
        # total_trucks is not an availability field; PUT is the way to change it.
        assert response.status_code == 422

    def test_missing_station_returns_404(self, client, seeded):
        assert (
            client.patch(f"{BASE}/9999/availability", json={"available_trucks": 1}).status_code
            == 404
        )
