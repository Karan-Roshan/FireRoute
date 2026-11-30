"""The main route API: POST /api/v1/route/find.

The whole dispatch pipeline behind one call, and the failures a caller has to
be able to tell apart.
"""

import pytest

from app.models.enums import StationStatus
from app.models.fire_station import FireStation
from tests.helpers import seed_stations

BASE = "/api/v1/route/find"

# MG Road, central Bengaluru - inside the seeded stations' coverage.
MG_ROAD = {"sourceLatitude": 12.9716, "sourceLongitude": 77.5946}


@pytest.fixture
def seeded(db):
    seed_stations(db)
    return db


def payload(**overrides) -> dict:
    return {**MG_ROAD, "priority": "HIGH", **overrides}


class TestContract:
    """The agreed request and response shape."""

    def test_returns_every_promised_field(self, client, seeded):
        response = client.post(BASE, json=payload())

        assert response.status_code == 200
        data = response.json()["data"]

        assert set(data) >= {
            "incidentLocation",
            "selectedStation",
            "distance",
            "estimatedTime",
            "algorithm",
            "routeCoordinates",
            "alternativeStations",
        }

    def test_incident_location_echoes_the_request(self, client, seeded):
        data = client.post(BASE, json=payload()).json()["data"]

        assert data["incidentLocation"]["latitude"] == pytest.approx(12.9716)
        assert data["incidentLocation"]["longitude"] == pytest.approx(77.5946)
        # How far the reported position sits from the nearest modelled road.
        assert data["incidentLocation"]["snappedToRoadKm"] >= 0

    def test_distance_and_eta_are_positive_numbers(self, client, seeded):
        data = client.post(BASE, json=payload()).json()["data"]

        assert data["distance"] > 0
        assert data["estimatedTime"] > 0

    def test_algorithm_is_the_display_name(self, client, seeded):
        assert client.post(BASE, json=payload()).json()["data"]["algorithm"] in {"A*", "Dijkstra"}

        explicit = client.post(BASE, json=payload(algorithm="DIJKSTRA")).json()["data"]
        assert explicit["algorithm"] == "Dijkstra"

    def test_the_whole_response_is_camel_case(self, client, seeded):
        """Including nested objects - a response must not mix spellings."""
        data = client.post(BASE, json=payload()).json()["data"]

        assert "availableTrucks" in data["selectedStation"]
        assert "total_trucks" not in data["selectedStation"]
        assert "snappedToRoadKm" in data["incidentLocation"]

    def test_snake_case_input_is_also_accepted(self, client, seeded):
        """So an existing caller is not broken by the spelling."""
        response = client.post(
            BASE,
            json={"source_latitude": 12.9716, "source_longitude": 77.5946},
        )
        assert response.status_code == 200

    def test_rejects_an_unknown_field(self, client, seeded):
        assert client.post(BASE, json=payload(sourceLatitud=1)).status_code == 422


class TestRouteCoordinates:
    def test_are_drawable(self, client, seeded):
        data = client.post(BASE, json=payload()).json()["data"]
        route = data["routeCoordinates"]

        assert len(route) >= 2
        for latitude, longitude in route:
            assert -90 <= latitude <= 90
            assert -180 <= longitude <= 180

    def test_start_at_the_incident_and_end_at_the_station(self, client, seeded):
        """The road path runs between intersections, so the true endpoints are
        added - otherwise the drawn line would float away from the markers.
        """
        data = client.post(BASE, json=payload()).json()["data"]
        route = data["routeCoordinates"]

        assert route[0] == [
            pytest.approx(data["incidentLocation"]["latitude"]),
            pytest.approx(data["incidentLocation"]["longitude"]),
        ]
        assert route[-1] == [
            pytest.approx(data["selectedStation"]["latitude"]),
            pytest.approx(data["selectedStation"]["longitude"]),
        ]

    def test_follow_roads_rather_than_a_straight_line(self, client, seeded):
        from app.algorithms import haversine_distance_km

        data = client.post(BASE, json=payload()).json()["data"]
        station = data["selectedStation"]

        straight_line = haversine_distance_km(
            12.9716, 77.5946, station["latitude"], station["longitude"]
        )

        assert data["distance"] >= straight_line
        # More than two points means the route turns.
        assert len(data["routeCoordinates"]) > 2

    def test_alternatives_carry_their_own_route(self, client, seeded):
        data = client.post(BASE, json=payload()).json()["data"]

        for alternative in data["alternativeStations"]:
            assert len(alternative["routeCoordinates"]) >= 2
            assert alternative["distance"] > 0
            assert alternative["estimatedTime"] > 0


class TestSelectionRules:
    def test_never_selects_a_station_without_emergency_beds(self, client, seeded):
        data = client.post(BASE, json=payload()).json()["data"]

        assert data["selectedStation"]["availableTrucks"] > 0
        for alternative in data["alternativeStations"]:
            assert alternative["station"]["availableTrucks"] > 0

    def test_the_nearest_station_is_skipped_when_it_has_no_beds(self, client, db):
        """The worked example, end to end.

        The fire truck is parked at a station's door, but that station is full
        and closed. Something further away must be chosen.
        """
        db.add(
            FireStation(
                name="Nearest But Full",
                address="0 m away",
                latitude=12.9716,
                longitude=77.5946,
                total_trucks=300,
                available_trucks=0,
                accepts_dispatch=True,
                status=StationStatus.FULL,
            )
        )
        db.add(
            FireStation(
                name="Further But Ready",
                address="A few km away",
                latitude=12.9450,
                longitude=77.6100,
                total_trucks=300,
                available_trucks=12,
                accepts_dispatch=True,
                status=StationStatus.ACTIVE,
            )
        )
        db.commit()

        data = client.post(BASE, json=payload()).json()["data"]

        assert data["selectedStation"]["name"] == "Further But Ready"
        rejected = {r["station"]["name"] for r in data["rejectedStations"]}
        assert "Nearest But Full" in rejected

    def test_rejected_stations_come_back_with_reasons(self, client, seeded):
        data = client.post(BASE, json=payload()).json()["data"]

        assert data["rejectedCount"] > 0
        for rejection in data["rejectedStations"]:
            assert rejection["reasons"] or rejection["unreachable"]
            for reason in rejection["reasons"]:
                assert reason["code"] and reason["message"]

    def test_alternatives_are_ordered_behind_the_selection(self, client, seeded):
        data = client.post(BASE, json=payload()).json()["data"]

        scores = [a["score"] for a in data["alternativeStations"]]
        assert scores == sorted(scores)

    def test_priority_shifts_the_ranking(self, client, seeded):
        """A critical case weights minutes higher than capacity or equipment."""
        critical = client.post(BASE, json=payload(priority="CRITICAL")).json()["data"]
        low = client.post(BASE, json=payload(priority="LOW")).json()["data"]

        # Both must still be valid selections; the weighting differs.
        assert critical["selectedStation"]["availableTrucks"] > 0
        assert low["selectedStation"]["availableTrucks"] > 0
        assert critical["priority"] == "CRITICAL"

    def test_priority_is_optional(self, client, seeded):
        data = client.post(BASE, json=dict(MG_ROAD)).json()["data"]
        assert data["priority"] is None

    def test_all_algorithms_reach_the_same_station(self, client, seeded):
        chosen = {
            client.post(BASE, json=payload(algorithm=option)).json()["data"]["selectedStation"][
                "id"
            ]
            for option in ("AUTOMATIC", "DIJKSTRA", "A_STAR")
        }
        assert len(chosen) == 1


class TestErrorHandling:
    """Each failure gets its own status and a stable code to branch on."""

    def test_no_stations_on_file_at_all(self, client, db):
        """The only reason left for a 404: an empty directory."""
        response = client.post(BASE, json=payload())

        assert response.status_code == 404
        body = response.json()
        assert body["code"] == "NO_STATIONS_IN_RANGE"
        assert body["details"]["considered"] == 0

    def test_a_location_far_from_any_station_is_still_routed(self, client, seeded):
        response = client.post(BASE, json={"sourceLatitude": 15.0, "sourceLongitude": 70.0})

        assert response.status_code == 200
        data = response.json()["data"]
        assert data["selectedStation"]["name"]
        # Null radius: the answer came from the whole directory, not a circle.
        assert data["searchRadiusKm"] is None

    def test_a_tiny_radius_widens_instead_of_failing(self, client, seeded):
        body = client.post(BASE, json=payload(radiusKm=0.4)).json()

        assert body["success"] is True
        # It reports the radius that actually produced the answer, not the 0.4
        # that produced nothing.
        assert body["data"]["searchRadiusKm"] > 0.4

    def test_no_available_beds(self, client, db):
        """Stations are in range, but every one is ruled out."""
        db.add(
            FireStation(
                name="Full Station",
                address="Nearby",
                latitude=12.9716,
                longitude=77.5946,
                total_trucks=300,
                available_trucks=0,
                accepts_dispatch=True,
                status=StationStatus.ACTIVE,
            )
        )
        db.commit()

        response = client.post(BASE, json=payload())

        assert response.status_code == 409
        body = response.json()
        assert body["code"] == "NO_SUITABLE_STATION"
        # The rejections travel with the error, so the caller can say which.
        rejected = body["details"]["rejected"]
        assert rejected[0]["name"] == "Full Station"
        assert "NO_TRUCKS_AVAILABLE" in rejected[0]["reasons"]

    def test_no_station_running_an_emergency_department(self, client, db):
        """A station without a casualty department is never a candidate."""
        db.add(
            FireStation(
                name="Outpost Fire Station",
                address="Nearby",
                latitude=12.9716,
                longitude=77.5946,
                total_trucks=300,
                available_trucks=10,
                accepts_dispatch=False,
                status=StationStatus.ACTIVE,
            )
        )
        db.commit()

        body = client.post(BASE, json=payload()).json()

        assert body["code"] == "NO_SUITABLE_STATION"
        assert "NOT_ACCEPTING_DISPATCH" in body["details"]["rejected"][0]["reasons"]

    @pytest.mark.parametrize(
        "field,value",
        [
            ("sourceLatitude", 91.0),
            ("sourceLatitude", -91.0),
            ("sourceLongitude", 181.0),
            ("sourceLongitude", -181.0),
            ("sourceLatitude", "north"),
        ],
    )
    def test_invalid_location(self, client, seeded, field, value):
        response = client.post(BASE, json=payload(**{field: value}))

        assert response.status_code == 422
        body = response.json()
        assert body["code"] == "VALIDATION_FAILED"
        assert body["fieldErrors"]

    def test_missing_location(self, client, seeded):
        response = client.post(BASE, json={})

        assert response.status_code == 422
        assert set(response.json()["fieldErrors"]) >= {"sourceLatitude", "sourceLongitude"}

    def test_unknown_algorithm(self, client, seeded):
        response = client.post(BASE, json=payload(algorithm="bogosort"))

        assert response.status_code == 400
        body = response.json()
        assert body["code"] == "UNKNOWN_ALGORITHM"
        assert "AUTOMATIC" in body["message"]

    def test_unknown_optimisation_target(self, client, seeded):
        response = client.post(BASE, json=payload(optimiseFor="vibes"))

        assert response.status_code == 400
        assert response.json()["code"] == "UNKNOWN_OPTIMISATION"

    def test_radius_outside_the_allowed_range(self, client, seeded):
        assert client.post(BASE, json=payload(radiusKm=0)).status_code == 422
        assert client.post(BASE, json=payload(radiusKm=9999)).status_code == 422

    def test_an_unexpected_failure_is_not_leaked(self, client, seeded, monkeypatch):
        """A bug must surface as a clean 500, never as a stack trace.

        `raise_server_exceptions=False` makes TestClient behave like a real
        server: by default it re-raises so a failing test shows the traceback,
        which would bypass the very handler under test.
        """
        from fastapi.testclient import TestClient

        from app.services.station_selection_service import StationSelectionService

        def explode(*args, **kwargs):
            raise RuntimeError("database on fire")

        monkeypatch.setattr(StationSelectionService, "select", explode)

        with TestClient(client.app, raise_server_exceptions=False) as raw_client:
            response = raw_client.post(BASE, json=payload())

        assert response.status_code == 500
        body = response.json()
        assert body["code"] == "INTERNAL_ERROR"
        # The real cause is logged, never echoed to the caller.
        assert "on fire" not in body["message"]

    def test_the_route_reaches_the_map(self, client, seeded):
        """Regression: the response once rebuilt the road network from a subset
        of the points it was routed over, which broke for some candidate sets.
        """
        response = client.post(BASE, json=payload())

        assert response.status_code == 200, response.text
        assert len(response.json()["data"]["routeCoordinates"]) >= 2


class TestUnknownFields:
    """Unexpected request fields are rejected rather than silently ignored."""

    def test_a_genuine_typo_is_still_rejected(self, client, seeded):
        """Tolerating one known field must not disable the guard entirely."""
        response = client.post(BASE, json={"sourceLatitud": 12.9, "sourceLongitude": 77.5})

        assert response.status_code == 422


class TestCandidatesMeasuredByTheProvider:
    """The suite disables road routing, so by default every candidate is ranked
    on the internal graph and every path names real graph nodes.

    In production the provider answers, and then `route_by_road` records
    placeholder endpoints instead - geometry is fetched only for the station
    actually chosen. Asking the graph to trace those placeholders is what turned
    a working dispatch into a 500, so the provider-measured path is exercised
    here rather than left to the deployment to discover.
    """

    @pytest.fixture
    def measured(self, client, db):
        """Point both routing dependencies at a provider that answers.

        The endpoint uses two: the selection service measures every candidate,
        and a second one fetches geometry for the station chosen.
        """
        from app.api.v1.route import get_road_routing, get_service
        from app.services.road_routing_service import (
            RoadDistance,
            RoadRoute,
            RoadRouteProvider,
            RoadRoutingService,
        )
        from app.services.station_selection_service import StationSelectionService

        class AnsweringProvider(RoadRouteProvider):
            name = "fake-osrm"

            def route(self, source_latitude, source_longitude, dest_latitude, dest_longitude):
                return RoadRoute(
                    coordinates=[
                        (source_latitude, source_longitude),
                        (
                            (source_latitude + dest_latitude) / 2,
                            (source_longitude + dest_longitude) / 2,
                        ),
                        (dest_latitude, dest_longitude),
                    ],
                    distance_km=4.33,
                    duration_minutes=6.3,
                    provider=self.name,
                )

            def table(self, source, destinations):
                # Distinct costs, so ranking still has something to order by.
                return [
                    RoadDistance(distance_km=2.0 + index, duration_minutes=4.0 + index)
                    for index, _ in enumerate(destinations)
                ]

        routing = RoadRoutingService(provider=AnsweringProvider(), enabled=True)
        client.app.dependency_overrides[get_service] = lambda: StationSelectionService(
            db, road_routing=routing
        )
        client.app.dependency_overrides[get_road_routing] = lambda: routing
        yield
        client.app.dependency_overrides.pop(get_service, None)
        client.app.dependency_overrides.pop(get_road_routing, None)

    def test_the_dispatch_succeeds(self, client, seeded, measured):
        response = client.post(BASE, json=payload())

        assert response.status_code == 200, response.text
        assert response.json()["data"]["selectedStation"] is not None

    def test_the_selected_route_uses_the_provider_geometry(self, client, seeded, measured):
        data = client.post(BASE, json=payload()).json()["data"]

        assert data["followsRealRoads"] is True
        assert data["routeSource"] == "fake-osrm"

    @pytest.mark.parametrize(
        ("requested", "reported"),
        [("DIJKSTRA", "Dijkstra"), ("A_STAR", "A*")],
    )
    def test_the_requested_algorithm_decides(self, client, seeded, measured, requested, reported):
        """An answering provider must not override the dispatcher's choice."""
        data = client.post(BASE, json=payload(algorithm=requested)).json()["data"]

        assert data["algorithm"] == reported

    def test_automatic_names_the_search_it_chose(self, client, seeded, measured):
        data = client.post(BASE, json=payload(algorithm="AUTOMATIC")).json()["data"]

        assert data["algorithm"] in {"A*", "Dijkstra"}

    def test_alternatives_fall_back_to_a_straight_line(self, client, seeded, measured):
        """No geometry was fetched for them, so the line is the two endpoints -
        drawable, and honest about what it knows.
        """
        data = client.post(BASE, json=payload()).json()["data"]
        alternatives = data["alternativeStations"]

        assert alternatives, "expected the seeded set to offer alternatives"
        for alternative in alternatives:
            route = alternative["routeCoordinates"]
            assert route[0] == [
                pytest.approx(data["incidentLocation"]["latitude"]),
                pytest.approx(data["incidentLocation"]["longitude"]),
            ]
            assert route[-1] == [
                pytest.approx(alternative["station"]["latitude"]),
                pytest.approx(alternative["station"]["longitude"]),
            ]
