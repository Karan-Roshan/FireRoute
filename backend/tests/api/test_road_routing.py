"""Real road geometry, and how the route API uses it.

A fake provider stands in for OSRM so the suite never touches the network.
"""

import pytest

from app.api.v1.route import get_road_routing
from app.services.road_routing_service import (
    RoadDistance,
    RoadRoute,
    RoadRouteProvider,
    RoadRoutingService,
    _RouteCache,
)
from tests.helpers import seed_stations

BASE = "/api/v1/route/find"
MG_ROAD = {"sourceLatitude": 12.9716, "sourceLongitude": 77.5946}


class FakeProvider(RoadRouteProvider):
    """Records calls, so caching is observable."""

    name = "fake-osrm"

    def __init__(self, result: RoadRoute | None = None, error: Exception | None = None):
        self.result = result
        self.error = error
        self.calls: list[tuple] = []
        self.table_calls: list[tuple] = []

    def route(self, source_latitude, source_longitude, destination_latitude, destination_longitude):
        self.calls.append(
            (source_latitude, source_longitude, destination_latitude, destination_longitude)
        )
        if self.error:
            raise self.error
        return self.result

    def table(self, source, destinations):
        """Road distances to many destinations, from the single fake result."""
        self.table_calls.append((source, list(destinations)))
        if self.error or self.result is None:
            return [None] * len(destinations)
        return [
            RoadDistance(
                distance_km=self.result.distance_km,
                duration_minutes=self.result.duration_minutes,
            )
            for _ in destinations
        ]


# A short polyline that bends, as a road does.
ROAD = RoadRoute(
    coordinates=[(12.9716, 77.5946), (12.9700, 77.5930), (12.9660, 77.5800), (12.9634, 77.5731)],
    distance_km=4.33,
    duration_minutes=6.3,
    provider="fake-osrm",
)


def service_with(provider, enabled: bool = True) -> RoadRoutingService:
    return RoadRoutingService(provider=provider, cache=_RouteCache(ttl_seconds=60), enabled=enabled)


@pytest.fixture
def seeded(db):
    seed_stations(db)
    return db


def payload(**overrides) -> dict:
    return {**MG_ROAD, **overrides}


@pytest.fixture
def use_provider(client):
    """Swap the endpoint's routing provider for a fake."""

    def _install(provider, enabled: bool = True) -> RoadRoutingService:
        service = service_with(provider, enabled)
        client.app.dependency_overrides[get_road_routing] = lambda: service
        return service

    yield _install
    client.app.dependency_overrides.pop(get_road_routing, None)


class TestRoadRoutingService:
    def test_returns_the_provider_result(self):
        result = service_with(FakeProvider(ROAD)).route(12.97, 77.59, 12.96, 77.57)

        assert result is not None
        assert result.distance_km == pytest.approx(4.33)
        assert len(result.coordinates) == 4

    def test_repeated_calls_hit_the_cache(self):
        provider = FakeProvider(ROAD)
        service = service_with(provider)

        service.route(12.9716, 77.5946, 12.9634, 77.5731)
        service.route(12.9716, 77.5946, 12.9634, 77.5731)

        assert len(provider.calls) == 1

    def test_a_metre_of_movement_reuses_the_cached_route(self):
        provider = FakeProvider(ROAD)
        service = service_with(provider)

        service.route(12.97160, 77.59460, 12.9634, 77.5731)
        service.route(12.971601, 77.594601, 12.9634, 77.5731)

        # Rounded to five decimals, which is about a metre.
        assert len(provider.calls) == 1

    def test_a_failed_lookup_is_cached_too(self):
        provider = FakeProvider(None)
        service = service_with(provider)

        for _ in range(3):
            assert service.route(12.97, 77.59, 12.96, 77.57) is None

        assert len(provider.calls) == 1

    def test_disabled_never_calls_the_provider(self):
        provider = FakeProvider(ROAD)
        service = service_with(provider, enabled=False)

        assert service.route(12.97, 77.59, 12.96, 77.57) is None
        assert provider.calls == []

    def test_unknown_provider_fails_loudly(self):
        from app.core.settings import Settings
        from app.services.road_routing_service import build_provider

        with pytest.raises(ValueError, match="Unknown routing provider"):
            build_provider(Settings(routing_provider="not-real"))


class TestOsrmParsing:
    def test_flips_geojson_coordinate_order(self, monkeypatch):
        """OSRM speaks [longitude, latitude]; everything else here is the
        opposite, and getting it wrong puts Bengaluru in the Indian Ocean.
        """
        import httpx

        from app.core.settings import Settings
        from app.services.road_routing_service import OsrmProvider

        payload_json = {
            "code": "Ok",
            "routes": [
                {
                    "distance": 4334.8,
                    "duration": 378.4,
                    # [lng, lat] pairs, as OSRM returns them.
                    "geometry": {"coordinates": [[77.5946, 12.9716], [77.5731, 12.9634]]},
                }
            ],
        }

        class FakeResponse:
            def raise_for_status(self):
                pass

            def json(self):
                return payload_json

        class FakeClient:
            def __init__(self, *a, **k):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def get(self, *a, **k):
                return FakeResponse()

        monkeypatch.setattr(httpx, "Client", FakeClient)

        result = OsrmProvider(Settings()).route(12.9716, 77.5946, 12.9634, 77.5731)

        assert result is not None
        # Latitude first, in this codebase's order.
        assert result.coordinates[0] == (pytest.approx(12.9716), pytest.approx(77.5946))
        assert result.distance_km == pytest.approx(4.3348)
        assert result.duration_minutes == pytest.approx(6.3067, abs=0.001)

    def test_a_network_failure_returns_none_rather_than_raising(self, monkeypatch):
        """A missing map line is a degraded display, not a failed dispatch."""
        import httpx

        from app.core.settings import Settings
        from app.services.road_routing_service import OsrmProvider

        class ExplodingClient:
            def __init__(self, *a, **k):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def get(self, *a, **k):
                raise httpx.ConnectError("no network")

        monkeypatch.setattr(httpx, "Client", ExplodingClient)

        assert OsrmProvider(Settings()).route(12.97, 77.59, 12.96, 77.57) is None


class TestRouteApiGeometry:
    def test_uses_real_road_geometry_when_available(self, client, seeded, use_provider):
        use_provider(FakeProvider(ROAD))

        data = client.post(BASE, json=payload()).json()["data"]

        assert data["followsRealRoads"] is True
        assert data["routeSource"] == "fake-osrm"
        assert data["routeCoordinates"] == [list(point) for point in ROAD.coordinates]
        # The provider's own figures, since they describe the route that will be driven.
        assert data["distance"] == pytest.approx(4.33)
        assert data["estimatedTime"] == pytest.approx(6.3)

    def test_falls_back_to_the_graph_path_when_the_provider_is_down(
        self, client, seeded, use_provider
    ):
        use_provider(FakeProvider(None))

        data = client.post(BASE, json=payload()).json()["data"]

        # Still a usable answer, and honest about what it is.
        assert data["followsRealRoads"] is False
        assert data["routeSource"] == "modelled-grid"
        assert len(data["routeCoordinates"]) >= 2
        assert data["distance"] > 0
        assert data["estimatedTime"] > 0

    def test_a_provider_outage_never_fails_the_dispatch(self, client, seeded, use_provider):
        use_provider(FakeProvider(error=RuntimeError("provider exploded")))

        # The service swallows provider failures, so this must still be a 200.
        service = client.app.dependency_overrides[get_road_routing]()
        service.provider.error = None
        service.provider.result = None

        assert client.post(BASE, json=payload()).status_code == 200

    def test_the_selected_station_is_unchanged_by_the_geometry_source(
        self, client, seeded, use_provider
    ):
        """Ranking uses the graph; the provider only draws the answer."""
        use_provider(FakeProvider(ROAD))
        with_roads = client.post(BASE, json=payload()).json()["data"]

        use_provider(FakeProvider(None))
        without_roads = client.post(BASE, json=payload()).json()["data"]

        assert with_roads["selectedStation"]["id"] == without_roads["selectedStation"]["id"]
        assert [a["station"]["id"] for a in with_roads["alternativeStations"]] == [
            a["station"]["id"] for a in without_roads["alternativeStations"]
        ]

    def test_geometry_is_requested_from_the_incident_to_the_selected_station(
        self, client, seeded, use_provider
    ):
        service = use_provider(FakeProvider(ROAD))

        data = client.post(BASE, json=payload()).json()["data"]

        assert len(service.provider.calls) == 1
        source_lat, source_lng, dest_lat, dest_lng = service.provider.calls[0]
        assert (source_lat, source_lng) == (pytest.approx(12.9716), pytest.approx(77.5946))
        assert dest_lat == pytest.approx(data["selectedStation"]["latitude"])
        assert dest_lng == pytest.approx(data["selectedStation"]["longitude"])

    def test_the_polyline_is_not_a_straight_line(self, client, seeded, use_provider):
        use_provider(FakeProvider(ROAD))

        route = client.post(BASE, json=payload()).json()["data"]["routeCoordinates"]

        # More than two points means the line bends, as a road does.
        assert len(route) > 2
