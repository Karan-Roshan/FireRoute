"""Location endpoints and the geocoding service.

A fake provider stands in for Nominatim so the suite never touches the network:
tests stay fast, deterministic, and do not consume a rate-limited quota.
"""

import pytest

from app.api.v1.location import get_service
from app.exceptions.api_exceptions import AddressNotFoundError, ServiceUnavailableError
from app.services.geocoding_service import (
    GeocodeResult,
    GeocodingProvider,
    GeocodingService,
    _TtlCache,
)

BASE = "/api/v1/location"


class FakeProvider(GeocodingProvider):
    """Records calls so caching and rate-limiting behaviour is observable."""

    name = "fake"

    def __init__(self, result=None, reverse_result=None, error=None, suggestions=None):
        self.result = result
        self.reverse_result = reverse_result
        self.error = error
        self.suggestions = suggestions or []
        self.geocode_calls: list[str] = []
        self.reverse_calls: list[tuple[float, float]] = []
        self.suggest_calls: list[tuple[str, int]] = []

    def geocode(self, address: str):
        self.geocode_calls.append(address)
        if self.error:
            raise self.error
        return self.result

    def reverse(self, latitude: float, longitude: float):
        self.reverse_calls.append((latitude, longitude))
        if self.error:
            raise self.error
        return self.reverse_result

    def suggest(self, query: str, limit: int):
        self.suggest_calls.append((query, limit))
        if self.error:
            raise self.error
        return self.suggestions[:limit]


VICTORIA = GeocodeResult(12.9635, 77.5737, "Victoria Fire Station, Bengaluru, Karnataka, India")
AIIMS = GeocodeResult(28.5672, 77.2100, "AIIMS, Ansari Nagar, New Delhi, Delhi, India")
SAFDARJUNG = GeocodeResult(28.5679, 77.2065, "Safdarjung Fire Station, New Delhi, Delhi, India")


def service_with(provider: GeocodingProvider) -> GeocodingService:
    """A service with its own cache, so tests cannot leak into each other."""
    return GeocodingService(provider=provider, cache=_TtlCache(ttl_seconds=60))


@pytest.fixture
def use_provider(client):
    """Swap the endpoint's provider for a fake."""

    def _install(provider: GeocodingProvider) -> GeocodingService:
        service = service_with(provider)
        client.app.dependency_overrides[get_service] = lambda: service
        return service

    yield _install
    client.app.dependency_overrides.pop(get_service, None)


class TestGeocodeEndpoint:
    def test_resolves_an_address(self, client, use_provider):
        use_provider(FakeProvider(result=VICTORIA))

        response = client.get(f"{BASE}/geocode", params={"address": "Victoria Fire Station"})

        assert response.status_code == 200
        data = response.json()["data"]
        assert data["latitude"] == pytest.approx(12.9635)
        assert data["longitude"] == pytest.approx(77.5737)
        assert data["address"].startswith("Victoria Fire Station")
        assert data["source"] == "GEOCODED"
        assert data["provider"] == "fake"

    def test_unknown_address_returns_404_not_500(self, client, use_provider):
        use_provider(FakeProvider(result=None))

        response = client.get(f"{BASE}/geocode", params={"address": "nowhere at all"})

        assert response.status_code == 404
        body = response.json()
        assert body["success"] is False
        assert "No location found" in body["message"]

    def test_provider_failure_returns_503_so_the_caller_can_retry(self, client, use_provider):
        use_provider(FakeProvider(error=ServiceUnavailableError("geocoder down")))

        response = client.get(f"{BASE}/geocode", params={"address": "Victoria Fire Station"})

        assert response.status_code == 503
        assert response.json()["success"] is False

    def test_rejects_a_too_short_address(self, client, use_provider):
        use_provider(FakeProvider(result=VICTORIA))

        assert client.get(f"{BASE}/geocode", params={"address": "x"}).status_code == 422

    def test_requires_an_address(self, client, use_provider):
        use_provider(FakeProvider(result=VICTORIA))

        assert client.get(f"{BASE}/geocode").status_code == 422


class TestSuggestEndpoint:
    def test_returns_ranked_candidates_with_their_coordinates(self, client, use_provider):
        use_provider(FakeProvider(suggestions=[AIIMS, SAFDARJUNG]))

        response = client.get(f"{BASE}/suggest", params={"query": "station delhi"})

        assert response.status_code == 200
        data = response.json()["data"]
        assert [item["name"] for item in data] == ["AIIMS", "Safdarjung Fire Station"]
        # Coordinates travel with the suggestion, so picking one costs no
        # second lookup.
        assert data[0]["latitude"] == pytest.approx(28.5672)
        assert data[0]["longitude"] == pytest.approx(77.2100)
        assert data[0]["context"] == "Ansari Nagar, New Delhi, Delhi, India"
        assert data[0]["address"] == AIIMS.address

    def test_no_match_is_an_empty_list_not_a_404(self, client, use_provider):
        use_provider(FakeProvider(suggestions=[]))

        response = client.get(f"{BASE}/suggest", params={"query": "zzzzzz"})

        # A dropdown that is still filling in is not a failed request.
        assert response.status_code == 200
        assert response.json()["data"] == []

    def test_honours_the_requested_limit(self, client, use_provider):
        provider = FakeProvider(suggestions=[AIIMS, SAFDARJUNG, VICTORIA])
        use_provider(provider)

        response = client.get(f"{BASE}/suggest", params={"query": "station", "limit": 2})

        assert len(response.json()["data"]) == 2

    def test_rejects_a_query_shorter_than_the_minimum(self, client, use_provider):
        use_provider(FakeProvider(suggestions=[AIIMS]))

        assert client.get(f"{BASE}/suggest", params={"query": "ai"}).status_code == 422

    def test_rejects_an_oversized_limit(self, client, use_provider):
        use_provider(FakeProvider(suggestions=[AIIMS]))

        response = client.get(f"{BASE}/suggest", params={"query": "aiims", "limit": 50})
        assert response.status_code == 422

    def test_provider_failure_returns_503(self, client, use_provider):
        use_provider(FakeProvider(error=ServiceUnavailableError("geocoder down")))

        response = client.get(f"{BASE}/suggest", params={"query": "aiims"})

        assert response.status_code == 503


class TestReverseEndpoint:
    def test_describes_a_coordinate(self, client, use_provider):
        use_provider(FakeProvider(reverse_result="MG Road, Bengaluru"))

        response = client.get(f"{BASE}/reverse", params={"latitude": 12.9716, "longitude": 77.5946})

        assert response.status_code == 200
        data = response.json()["data"]
        assert data["address"] == "MG Road, Bengaluru"
        assert data["source"] == "REVERSE_GEOCODED"

    def test_a_nameless_coordinate_still_succeeds(self, client, use_provider):
        use_provider(FakeProvider(reverse_result=None))

        response = client.get(f"{BASE}/reverse", params={"latitude": 0.0, "longitude": 0.0})

        # A GPS fix is usable without a street name, so this must not fail.
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["address"] is None
        assert data["source"] == "MANUAL"
        assert data["latitude"] == 0.0

    @pytest.mark.parametrize(
        "latitude,longitude",
        [(91.0, 77.0), (-91.0, 77.0), (12.0, 181.0), (12.0, -181.0)],
    )
    def test_rejects_out_of_range_coordinates(self, client, use_provider, latitude, longitude):
        use_provider(FakeProvider(reverse_result="somewhere"))

        response = client.get(
            f"{BASE}/reverse", params={"latitude": latitude, "longitude": longitude}
        )

        assert response.status_code == 422
        assert response.json()["success"] is False

    def test_accepts_the_exact_range_boundaries(self, client, use_provider):
        use_provider(FakeProvider(reverse_result="edge of the world"))

        for latitude, longitude in [(90.0, 180.0), (-90.0, -180.0)]:
            response = client.get(
                f"{BASE}/reverse", params={"latitude": latitude, "longitude": longitude}
            )
            assert response.status_code == 200

    def test_rejects_non_numeric_coordinates(self, client, use_provider):
        use_provider(FakeProvider(reverse_result="somewhere"))

        response = client.get(f"{BASE}/reverse", params={"latitude": "north", "longitude": "77.0"})
        assert response.status_code == 422


class TestGeocodingService:
    def test_repeated_lookups_hit_the_cache(self):
        provider = FakeProvider(result=VICTORIA)
        service = service_with(provider)

        service.geocode("Victoria Fire Station")
        service.geocode("Victoria Fire Station")

        # The second call is served from cache: geocoding is rate limited.
        assert len(provider.geocode_calls) == 1

    def test_cache_key_ignores_case_and_extra_whitespace(self):
        provider = FakeProvider(result=VICTORIA)
        service = service_with(provider)

        service.geocode("Victoria Fire Station")
        service.geocode("  victoria   FIRE  STATION  ")

        assert len(provider.geocode_calls) == 1

    def test_a_failed_lookup_is_cached_too(self):
        provider = FakeProvider(result=None)
        service = service_with(provider)

        for _ in range(3):
            with pytest.raises(AddressNotFoundError):
                service.geocode("nowhere at all")

        # A bad address must not be re-sent on every keystroke.
        assert len(provider.geocode_calls) == 1

    def test_blank_address_never_reaches_the_provider(self):
        provider = FakeProvider(result=VICTORIA)
        service = service_with(provider)

        with pytest.raises(AddressNotFoundError):
            service.geocode("   ")

        assert provider.geocode_calls == []

    def test_suggestions_are_cached(self):
        provider = FakeProvider(suggestions=[AIIMS])
        service = service_with(provider)

        service.suggest("aiims delhi")
        service.suggest("  AIIMS   Delhi ")

        # Typing pauses on the same text must not each cost a rate-limited call.
        assert len(provider.suggest_calls) == 1

    def test_rows_naming_the_same_place_are_collapsed(self):
        """The station, the bus stop and the station come back as one row."""
        provider = FakeProvider(
            suggestions=[
                GeocodeResult(28.5669, 77.2078, "A.I.I.M.S., Aurobindo Marg, New Delhi"),
                GeocodeResult(28.5669, 77.2078, "A.I.I.M.S., Aurobindo Marg, New Delhi"),
                GeocodeResult(28.5669, 77.2080, "A.I.I.M.S., Aurobindo Marg, New Delhi"),
                GeocodeResult(28.5689, 77.2137, "India Gate, Delhi"),
            ]
        )

        results = service_with(provider).suggest("aiims delhi")

        assert [r.address.partition(",")[0] for r in results] == [
            "A.I.I.M.S.",
            "India Gate",
        ]

    def test_a_too_short_query_never_reaches_the_provider(self):
        provider = FakeProvider(suggestions=[AIIMS])
        service = service_with(provider)

        assert service.suggest("ai") == []
        assert provider.suggest_calls == []

    def test_a_provider_without_autocomplete_returns_nothing(self):
        """The base implementation degrades to plain search, not an error."""

        class MinimalProvider(GeocodingProvider):
            name = "minimal"

            def geocode(self, address):
                return VICTORIA

            def reverse(self, latitude, longitude):
                return None

        assert service_with(MinimalProvider()).suggest("aiims delhi") == []

    def test_reverse_returns_none_rather_than_raising(self):
        service = service_with(FakeProvider(reverse_result=None))
        assert service.reverse(12.97, 77.59) is None

    def test_reverse_results_are_cached(self):
        provider = FakeProvider(reverse_result="MG Road")
        service = service_with(provider)

        service.reverse(12.9716, 77.5946)
        service.reverse(12.9716, 77.5946)

        assert len(provider.reverse_calls) == 1


class TestProviderSelection:
    def test_unknown_provider_fails_loudly_at_startup(self):
        from app.core.settings import Settings
        from app.services.geocoding_service import build_provider

        config = Settings(geocoding_provider="not-a-real-provider")

        with pytest.raises(ValueError, match="Unknown geocoding provider"):
            build_provider(config)

    def test_default_provider_is_nominatim(self):
        from app.services.geocoding_service import NominatimProvider, build_provider

        assert isinstance(build_provider(), NominatimProvider)
