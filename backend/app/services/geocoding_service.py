"""Address <-> coordinate conversion.

The provider is abstracted behind `GeocodingProvider` so switching from
Nominatim to Google or Mapbox is one class and one setting, with no change
anywhere else in the codebase.

Geocoding runs on the backend rather than in the browser for three reasons: a
browser cannot set the `User-Agent` Nominatim's usage policy requires, an API
key for a paid provider must never reach the bundle, and caching plus rate
limiting only work if every client shares them.
"""

import logging
import threading
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

import httpx

from app.core.settings import Settings, settings
from app.exceptions.api_exceptions import AddressNotFoundError, ServiceUnavailableError

logger = logging.getLogger(__name__)

# Autocomplete bounds, shared by the service and the endpoint that exposes it.
# Below the minimum the query matches half the country and costs a rate-limited
# call to say so; above the maximum the dropdown is longer than anyone reads.
MIN_SUGGEST_LENGTH = 3
MAX_SUGGESTIONS = 8


@dataclass(frozen=True, slots=True)
class GeocodeResult:
    """A resolved place."""

    latitude: float
    longitude: float
    address: str


class _TtlCache:
    """Tiny thread-safe TTL cache.

    Geocoding the same address repeatedly is common - a user retyping, or
    several fire trucks at one landmark - and each miss costs a rate-limited
    outbound call, so even a short TTL pays for itself.
    """

    def __init__(self, ttl_seconds: int, max_entries: int = 512) -> None:
        self._ttl = ttl_seconds
        self._max_entries = max_entries
        # Values are whatever the caller stored under its own key prefix: a
        # single result for a geocode, a list for a suggestion lookup.
        self._entries: dict[str, tuple[float, Any]] = {}
        self._lock = threading.Lock()

    def get(self, key: str) -> tuple[bool, Any]:
        """Return `(hit, value)`. A cached miss is a hit with value None, so a
        bad address is not re-sent to the provider on every keystroke.
        """
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                return False, None
            expires_at, value = entry
            if expires_at < time.monotonic():
                del self._entries[key]
                return False, None
            return True, value

    def put(self, key: str, value: Any) -> None:
        with self._lock:
            if len(self._entries) >= self._max_entries:
                # Cheap eviction: drop the oldest entry by expiry.
                oldest = min(self._entries, key=lambda k: self._entries[k][0])
                del self._entries[oldest]
            self._entries[key] = (time.monotonic() + self._ttl, value)

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()


class _RateLimiter:
    """Blocks so calls are at least `min_interval` apart.

    Nominatim allows one request per second and blocks abusers; self-limiting
    means a burst of typing cannot get the deployment banned.
    """

    def __init__(self, min_interval: float) -> None:
        self._min_interval = min_interval
        self._last_call = 0.0
        self._lock = threading.Lock()

    def acquire(self) -> None:
        if self._min_interval <= 0:
            return
        with self._lock:
            wait = self._min_interval - (time.monotonic() - self._last_call)
            if wait > 0:
                time.sleep(wait)
            self._last_call = time.monotonic()


class GeocodingProvider(ABC):
    """Contract every geocoding backend implements."""

    name: str

    @abstractmethod
    def geocode(self, address: str) -> GeocodeResult | None:
        """Resolve an address. Returns None when nothing matched."""

    @abstractmethod
    def reverse(self, latitude: float, longitude: float) -> str | None:
        """Describe a coordinate. Returns None when nothing matched."""

    def suggest(self, query: str, limit: int) -> list[GeocodeResult]:
        """Rank candidates for a partly typed address, best first.

        Not abstract: a provider with no autocomplete API is still a usable
        geocoder, and returning nothing degrades the box to plain search rather
        than breaking it.
        """
        return []


class NominatimProvider(GeocodingProvider):
    """OpenStreetMap's Nominatim. Free, keyless, rate limited."""

    name = "nominatim"

    def __init__(self, config: Settings) -> None:
        self._base_url = config.geocoding_base_url.rstrip("/")
        self._timeout = config.geocoding_timeout_seconds
        self._country_codes = config.geocoding_country_codes.strip()
        self._headers = {
            "User-Agent": config.geocoding_user_agent,
            "Accept": "application/json",
        }
        self._limiter = _RateLimiter(config.geocoding_min_interval_seconds)

    def _request(self, path: str, params: dict[str, str]) -> object:
        self._limiter.acquire()
        try:
            with httpx.Client(timeout=self._timeout, headers=self._headers) as client:
                response = client.get(f"{self._base_url}{path}", params=params)
                response.raise_for_status()
                return response.json()
        except httpx.HTTPError as exc:
            # Network trouble is the provider's problem, not the caller's input.
            logger.warning("Geocoding request failed: %s", exc)
            raise ServiceUnavailableError(
                "The geocoding service is unavailable. Enter coordinates directly, "
                "or try again shortly."
            ) from exc

    def geocode(self, address: str) -> GeocodeResult | None:
        params = {"q": address, "format": "jsonv2", "limit": "1", "addressdetails": "0"}
        if self._country_codes:
            params["countrycodes"] = self._country_codes

        payload = self._request("/search", params)
        if not isinstance(payload, list) or not payload:
            return None

        match = payload[0]
        try:
            return GeocodeResult(
                latitude=float(match["lat"]),
                longitude=float(match["lon"]),
                address=match.get("display_name") or address,
            )
        except (KeyError, TypeError, ValueError) as err:
            # A malformed result is a provider fault, not a missing address.
            logger.warning("Unparseable geocoding result: %r", match)
            raise ServiceUnavailableError(
                "The geocoding service returned an unusable result."
            ) from err

    def suggest(self, query: str, limit: int) -> list[GeocodeResult]:
        params = {
            "q": query,
            "format": "jsonv2",
            "limit": str(limit),
            "addressdetails": "0",
            # Collapse the near-duplicate rows Nominatim returns for one place,
            # which would otherwise fill the dropdown with the same address.
            "dedupe": "1",
        }
        if self._country_codes:
            params["countrycodes"] = self._country_codes

        payload = self._request("/search", params)
        if not isinstance(payload, list):
            return []

        suggestions: list[GeocodeResult] = []
        for match in payload:
            try:
                suggestions.append(
                    GeocodeResult(
                        latitude=float(match["lat"]),
                        longitude=float(match["lon"]),
                        address=match["display_name"],
                    )
                )
            except (KeyError, TypeError, ValueError):
                # One unusable row must not lose the rest of the list - unlike
                # geocode(), where the single result is all there is.
                logger.warning("Skipping unparseable suggestion: %r", match)
        return suggestions

    def reverse(self, latitude: float, longitude: float) -> str | None:
        payload = self._request(
            "/reverse",
            {"lat": str(latitude), "lon": str(longitude), "format": "jsonv2", "zoom": "18"},
        )
        if not isinstance(payload, dict):
            return None
        return payload.get("display_name")


_PROVIDERS: dict[str, type[GeocodingProvider]] = {
    NominatimProvider.name: NominatimProvider,
}


def build_provider(config: Settings = settings) -> GeocodingProvider:
    """Instantiate the configured provider."""
    try:
        provider_class = _PROVIDERS[config.geocoding_provider.lower()]
    except KeyError:
        raise ValueError(
            f"Unknown geocoding provider {config.geocoding_provider!r}. "
            f"Available: {sorted(_PROVIDERS)}"
        ) from None
    return provider_class(config)


def _drop_near_duplicates(results: list[GeocodeResult]) -> list[GeocodeResult]:
    """Collapse rows that name the same place.

    Nominatim's own `dedupe` still returns the metro station, the bus stop and
    the station itself as three rows with one name and coordinates a few metres
    apart, which fills the dropdown with what looks like the same answer typed
    three times. Matching on the leading name and a ~100 m grid keeps the
    highest-ranked of each group and leaves genuinely different places alone.
    """
    seen: set[tuple[str, float, float]] = set()
    unique: list[GeocodeResult] = []
    for result in results:
        name = result.address.partition(",")[0].strip().lower()
        key = (name, round(result.latitude, 3), round(result.longitude, 3))
        if key in seen:
            continue
        seen.add(key)
        unique.append(result)
    return unique


class GeocodingService:
    """Caching, normalising wrapper around a `GeocodingProvider`."""

    def __init__(
        self,
        provider: GeocodingProvider | None = None,
        cache: _TtlCache | None = None,
    ) -> None:
        self.provider = provider or build_provider()
        self._cache = cache if cache is not None else _shared_cache

    @staticmethod
    def _normalise(address: str) -> str:
        """Collapse whitespace and case so trivially different spellings share
        a cache entry.
        """
        return " ".join(address.split()).lower()

    def geocode(self, address: str) -> GeocodeResult:
        """Resolve an address to coordinates.

        Raises `AddressNotFoundError` when nothing matches, and
        `ServiceUnavailableError` when the provider itself fails - the caller
        should correct the address in the first case and retry in the second.
        """
        query = address.strip()
        if not query:
            raise AddressNotFoundError("Enter an address to look up")

        key = f"geocode:{self._normalise(query)}"
        hit, cached = self._cache.get(key)
        if hit:
            if cached is None:
                raise AddressNotFoundError(f"No location found for {query!r}")
            return cached

        result = self.provider.geocode(query)
        self._cache.put(key, result)

        if result is None:
            raise AddressNotFoundError(f"No location found for {query!r}")
        return result

    def suggest(self, query: str, limit: int = MAX_SUGGESTIONS) -> list[GeocodeResult]:
        """Candidates for a partly typed address.

        Returns an empty list rather than raising when the query is too short:
        an autocomplete box calls this on every pause in typing, and a half-typed
        address is not an error the dispatcher needs to see.

        Provider failures still raise `ServiceUnavailableError`, so the caller
        can tell "nothing matched" from "the geocoder is down".
        """
        query = " ".join(query.split())
        if len(query) < MIN_SUGGEST_LENGTH:
            return []

        limit = max(1, min(limit, MAX_SUGGESTIONS))
        key = f"suggest:{limit}:{self._normalise(query)}"
        hit, cached = self._cache.get(key)
        if hit:
            return list(cached)

        results = _drop_near_duplicates(self.provider.suggest(query, limit))
        self._cache.put(key, results)
        return results

    def reverse(self, latitude: float, longitude: float) -> str | None:
        """Describe a coordinate, or None if the provider has no name for it.

        Returns None rather than raising: a GPS fix is already usable without a
        street address, so a failed lookup must not block the caller.
        """
        key = f"reverse:{latitude:.5f},{longitude:.5f}"
        hit, cached = self._cache.get(key)
        if hit:
            return cached.address if cached else None

        address = self.provider.reverse(latitude, longitude)
        self._cache.put(
            key,
            GeocodeResult(latitude, longitude, address) if address else None,
        )
        return address


_shared_cache = _TtlCache(settings.geocoding_cache_ttl_seconds)
"""Process-wide cache, so every request shares the rate-limited results."""
