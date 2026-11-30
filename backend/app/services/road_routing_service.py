"""Real road geometry for the route that will actually be driven.

The graph search in `app.algorithms` ranks candidate stations: it is fast,
deterministic, works offline, and is what decides *where* the fire truck goes.
What it cannot produce is street geometry - its network is a modelled grid, so
drawing its path on a real map would show a route that visibly does not follow
the roads underneath it.

So the two are separated by what they are each good for:

* **Ranking** - the graph. Every candidate is compared on the same basis, with
  no outbound call per station and no dependency on a third party being up.
* **The drawn route** - a routing provider, once, for the station that was
  chosen. Real geometry, real distance, real duration.

That mirrors how dispatch systems actually work: cheap estimates to shortlist,
precise routing for the one route that matters. When the provider is
unreachable the graph path is used instead, and the response says which was
used rather than implying a precision it does not have.
"""

import logging
import threading
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass

import httpx

from app.core.settings import Settings, settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class RoadDistance:
    """Road distance and duration to one destination, without its geometry."""

    distance_km: float
    duration_minutes: float


@dataclass(frozen=True, slots=True)
class RoadRoute:
    """A route along real streets."""

    coordinates: list[tuple[float, float]]
    """Ordered (latitude, longitude) pairs, ready to draw as a polyline."""

    distance_km: float
    duration_minutes: float
    provider: str


class RoadRouteProvider(ABC):
    """Contract every road-routing backend implements."""

    name: str

    @abstractmethod
    def route(
        self,
        source_latitude: float,
        source_longitude: float,
        destination_latitude: float,
        destination_longitude: float,
    ) -> RoadRoute | None:
        """Return the driving route, or None when the provider has no answer."""

    @abstractmethod
    def table(
        self,
        source: tuple[float, float],
        destinations: list[tuple[float, float]],
    ) -> list[RoadDistance | None]:
        """Road distance and duration from one point to many, in one request.

        Returns a list matching `destinations` by position, with None where no
        route exists. Separate from `route` because ranking needs numbers for
        every candidate and geometry for none of them - fetching full routes to
        rank would cost one request per station.
        """


class OsrmProvider(RoadRouteProvider):
    """OSRM - the Open Source Routing Machine, over OpenStreetMap data.

    The public demo server needs no API key, which keeps the project runnable
    out of the box. It asks for considerate use, so this class rate-limits and
    caches; a deployment should point `ROUTING_BASE_URL` at its own instance.
    """

    name = "osrm"

    def __init__(self, config: Settings) -> None:
        self._base_url = config.routing_base_url.rstrip("/")
        self._timeout = config.routing_timeout_seconds
        self._profile = config.routing_profile
        self._min_interval = config.routing_min_interval_seconds
        self._last_call = 0.0
        self._lock = threading.Lock()

    def _throttle(self) -> None:
        if self._min_interval <= 0:
            return
        with self._lock:
            wait = self._min_interval - (time.monotonic() - self._last_call)
            if wait > 0:
                time.sleep(wait)
            self._last_call = time.monotonic()

    def table(
        self,
        source: tuple[float, float],
        destinations: list[tuple[float, float]],
    ) -> list[RoadDistance | None]:
        """OSRM's table service: one request, every candidate measured."""
        if not destinations:
            return []

        # Longitude first, source at index 0, destinations after it.
        points = ";".join(
            f"{longitude},{latitude}" for latitude, longitude in [source, *destinations]
        )
        path = f"/table/v1/{self._profile}/{points}"
        params = {
            "sources": "0",
            "destinations": ";".join(str(i) for i in range(1, len(destinations) + 1)),
            "annotations": "duration,distance",
        }

        self._throttle()
        try:
            with httpx.Client(timeout=self._timeout) as client:
                response = client.get(f"{self._base_url}{path}", params=params)
                response.raise_for_status()
                payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("Road distance table request failed: %s", exc)
            return [None] * len(destinations)

        if payload.get("code") != "Ok":
            logger.info("Road distance table unavailable: %s", payload.get("code"))
            return [None] * len(destinations)

        durations = (payload.get("durations") or [[]])[0]
        distances = (payload.get("distances") or [[]])[0]

        results: list[RoadDistance | None] = []
        for index in range(len(destinations)):
            duration = durations[index] if index < len(durations) else None
            distance = distances[index] if index < len(distances) else None
            if duration is None or distance is None:
                # OSRM returns null for a destination it cannot reach.
                results.append(None)
            else:
                results.append(
                    RoadDistance(
                        distance_km=float(distance) / 1000.0,
                        duration_minutes=float(duration) / 60.0,
                    )
                )
        return results

    def route(
        self,
        source_latitude: float,
        source_longitude: float,
        destination_latitude: float,
        destination_longitude: float,
    ) -> RoadRoute | None:
        # OSRM takes longitude first, which is the opposite of every other
        # coordinate in this codebase - a easy and silent mistake to make.
        path = (
            f"/route/v1/{self._profile}/"
            f"{source_longitude},{source_latitude};"
            f"{destination_longitude},{destination_latitude}"
        )
        params = {"overview": "full", "geometries": "geojson", "alternatives": "false"}

        self._throttle()
        try:
            with httpx.Client(timeout=self._timeout) as client:
                response = client.get(f"{self._base_url}{path}", params=params)
                response.raise_for_status()
                payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            # Never fatal: the caller falls back to the graph path.
            logger.warning("Road routing request failed: %s", exc)
            return None

        if payload.get("code") != "Ok" or not payload.get("routes"):
            logger.info("Road routing found no route: %s", payload.get("code"))
            return None

        best = payload["routes"][0]
        try:
            # GeoJSON is [longitude, latitude]; flip to this codebase's order.
            coordinates = [
                (float(latitude), float(longitude))
                for longitude, latitude in best["geometry"]["coordinates"]
            ]
            return RoadRoute(
                coordinates=coordinates,
                distance_km=float(best["distance"]) / 1000.0,
                duration_minutes=float(best["duration"]) / 60.0,
                provider=self.name,
            )
        except (KeyError, TypeError, ValueError) as exc:
            logger.warning("Unparseable road routing response: %s", exc)
            return None


_PROVIDERS: dict[str, type[RoadRouteProvider]] = {OsrmProvider.name: OsrmProvider}


def build_provider(config: Settings = settings) -> RoadRouteProvider:
    try:
        provider_class = _PROVIDERS[config.routing_provider.lower()]
    except KeyError:
        raise ValueError(
            f"Unknown routing provider {config.routing_provider!r}. "
            f"Available: {sorted(_PROVIDERS)}"
        ) from None
    return provider_class(config)


class _RouteCache:
    """Caches routes by rounded endpoints.

    Five decimal places is about a metre, so a fire truck that has not really
    moved reuses its route instead of spending another outbound call.
    """

    def __init__(self, ttl_seconds: int, max_entries: int = 256) -> None:
        self._ttl = ttl_seconds
        self._max_entries = max_entries
        self._entries: dict[tuple, tuple[float, RoadRoute | None]] = {}
        self._lock = threading.Lock()

    def get(self, key: tuple) -> tuple[bool, RoadRoute | None]:
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                return False, None
            expires_at, value = entry
            if expires_at < time.monotonic():
                del self._entries[key]
                return False, None
            return True, value

    def put(self, key: tuple, value: RoadRoute | None) -> None:
        with self._lock:
            if len(self._entries) >= self._max_entries:
                oldest = min(self._entries, key=lambda k: self._entries[k][0])
                del self._entries[oldest]
            self._entries[key] = (time.monotonic() + self._ttl, value)

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()


class RoadRoutingService:
    """Caching wrapper around a `RoadRouteProvider`."""

    def __init__(
        self,
        provider: RoadRouteProvider | None = None,
        cache: _RouteCache | None = None,
        enabled: bool | None = None,
    ) -> None:
        self.provider = provider or build_provider()
        self._cache = cache if cache is not None else _shared_cache
        self.enabled = settings.routing_enabled if enabled is None else enabled

    def table(
        self,
        source: tuple[float, float],
        destinations: list[tuple[float, float]],
    ) -> list[RoadDistance | None]:
        """Road distances from one point to many, or all None when disabled.

        Not cached: the source moves with the fire truck, so a cache keyed on it
        would almost never hit while growing without bound.
        """
        if not self.enabled or not destinations:
            return [None] * len(destinations)
        return self.provider.table(source, destinations)

    def route(
        self,
        source_latitude: float,
        source_longitude: float,
        destination_latitude: float,
        destination_longitude: float,
    ) -> RoadRoute | None:
        """Real road geometry between two points, or None.

        Returns None rather than raising: a missing map line is a degraded
        display, not a failed dispatch, and the caller already holds a usable
        path from the graph.
        """
        if not self.enabled:
            return None

        key = (
            round(source_latitude, 5),
            round(source_longitude, 5),
            round(destination_latitude, 5),
            round(destination_longitude, 5),
        )
        hit, cached = self._cache.get(key)
        if hit:
            return cached

        result = self.provider.route(
            source_latitude, source_longitude, destination_latitude, destination_longitude
        )
        self._cache.put(key, result)
        return result


_shared_cache = _RouteCache(settings.routing_cache_ttl_seconds)
