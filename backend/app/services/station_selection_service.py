"""Choosing where a fire truck should go.

The pipeline, in order:

    1. Find stations near the emergency.
    2. Drop those not taking dispatches.
    3. Drop those with no free available truck.
    4. Route to every survivor over the road network.
    5. Rank them with a min-heap.
    6. Take the best; the rest are alternatives.

Steps 2-3 are the hard filter: failing either one disqualifies a station
no matter how close it is. Only the survivors are ranked, and ranking is never
distance alone - see `score_candidate`.
"""

import logging
from dataclasses import dataclass
from heapq import heapify, heappop
from math import cos, radians

from sqlalchemy.orm import Session

from app.algorithms import (
    Algorithm,
    EdgeWeight,
    RouteResult,
    find_route,
    haversine_distance_km,
)
from app.exceptions.api_exceptions import BadRequestError
from app.models.enums import EmergencyPriority, UnmetRequirement
from app.models.fire_station import FireStation
from app.repositories.fire_station_repository import FireStationRepository
from app.services.road_network_service import RoadNetwork, road_network_cache
from app.services.road_routing_service import RoadRoutingService

logger = logging.getLogger(__name__)

# How far from the emergency to look. Beyond this a road fire truck is not a
# realistic option, and routing to every station in the database would cost far
# more than it could ever change the answer.
DEFAULT_SEARCH_RADIUS_KM = 25.0
MAX_SEARCH_RADIUS_KM = 200.0

# What to try when the requested radius turns up no station a truck could be
# taken to. The dispatcher asked for the nearest station, not for the nearest
# station inside an arbitrary circle: outside a city the nearest suitable one
# is routinely further than 25 km, and answering "none found" when one exists
# 40 km away is worse than answering with the drive it will take.
#
# The last step is unbounded - the whole database - so a fire truck anywhere in
# the country always gets an answer as long as one station exists.
SEARCH_ESCALATION_KM = (50.0, 100.0, MAX_SEARCH_RADIUS_KM)

# How many candidates get a real road measurement.
#
# A city can hold a thousand stations that pass the availability filter, and
# routing to all of them would be slow and pointless - the answer is never the
# nine-hundredth nearest. The shortlist is taken by straight-line distance,
# which is a lower bound on the drive, so a station that cannot be in the top
# few by road cannot be in the top few by air either.
MAX_ROUTED_CANDIDATES = 12

# Degrees of latitude per kilometre, for turning a radius into a bounding box.
_DEGREES_PER_KM = 1 / 111.32

# Ranking weights. They sum to 1, and every term they multiply is normalised to
# [0, 1] across the candidates, so no single factor can dominate by unit choice.
#
#   TIME      dominates: this is an emergency, and minutes are the currency.
#   DISTANCE  still counts - a shorter run is less exposure to traffic risk.
#   CAPACITY  guards against arriving to find the last truck taken.
WEIGHT_TRAVEL_TIME = 0.56
WEIGHT_DISTANCE = 0.22
WEIGHT_CAPACITY = 0.22


@dataclass(frozen=True, slots=True)
class RankingWeights:
    """How much each factor counts. The three always sum to 1."""

    travel_time: float = WEIGHT_TRAVEL_TIME
    distance: float = WEIGHT_DISTANCE
    capacity: float = WEIGHT_CAPACITY


# Priority shifts the balance rather than changing the rules.
#
# The more urgent the case, the more minutes dominate everything else: for a
# CRITICAL fire a better-equipped station three minutes further is the wrong
# choice, while for a LOW-priority transfer it is the right one. Weighting by
# priority is what makes the field mean something instead of being recorded and
# ignored.
PRIORITY_WEIGHTS: dict[EmergencyPriority, RankingWeights] = {
    EmergencyPriority.CRITICAL: RankingWeights(0.68, 0.16, 0.16),
    EmergencyPriority.HIGH: RankingWeights(0.59, 0.22, 0.19),
    EmergencyPriority.MEDIUM: RankingWeights(0.56, 0.22, 0.22),
    EmergencyPriority.LOW: RankingWeights(0.47, 0.24, 0.29),
}


def weights_for(priority: EmergencyPriority | None) -> RankingWeights:
    """Ranking weights for a priority level; the balanced default when unstated."""
    if priority is None:
        return RankingWeights()
    return PRIORITY_WEIGHTS.get(priority, RankingWeights())


# Free available trucks beyond which more stop counting.
#
# Capacity matters as headroom, not as a total: one spare truck could be taken
# while the fire truck is still en route, but a station with twenty is no better
# for *this* fire than one with six. Without this ceiling, a station with 28
# trucks outranks one with 18 that is two minutes closer - which is the wrong
# call, because those ten extra trucks cannot be used and the two minutes can.
SUFFICIENT_AVAILABLE_TRUCKS = 5


@dataclass(frozen=True, slots=True)
class RankedStation:
    """A station that survived the filter, with its route and score."""

    station: FireStation
    route: RouteResult
    score: float
    travel_time_minutes: float
    distance_km: float
    capacity_score: float

    @property
    def eta_minutes(self) -> float:
        return self.travel_time_minutes


@dataclass(frozen=True, slots=True)
class RejectedStation:
    """A station that was ruled out, and why."""

    station: FireStation
    reasons: list[UnmetRequirement]
    unreachable: bool = False


@dataclass(frozen=True, slots=True)
class SelectionResult:
    """The complete answer for one emergency."""

    selected: RankedStation | None
    alternatives: list[RankedStation]
    rejected: list[RejectedStation]
    algorithm_used: str
    network: RoadNetwork | None
    """The graph the routes were computed on.

    Returned rather than rebuilt by the caller: the network is derived from the
    bounding box of the source and *all* candidates, so reconstructing it from a
    subset - the selection and its alternatives, say - yields a different grid
    whose node ids do not match the paths in these results.
    """

    source_latitude: float
    source_longitude: float
    source_snap_distance_km: float
    """How far the reported position sits from the nearest modelled road."""

    considered: int
    """Stations within the search radius, before any filtering."""

    search_radius_km: float | None = None
    """The radius that produced this answer, or None when the search was
    unbounded. Larger than the radius asked for when nothing was found nearby -
    the crew should know the run is 80 km, not assume it is 25."""

    @property
    def network_source(self) -> str:
        return self.network.source if self.network else ""


def within_radius(
    stations: list[FireStation], latitude: float, longitude: float, radius_km: float
) -> list[FireStation]:
    """Stations inside a box around a point.

    A bounding box, not a circle: it is index-friendly, and it only ever
    includes slightly too much, which later steps discard anyway.
    """
    latitude_delta = radius_km * _DEGREES_PER_KM
    # Degrees of longitude shrink towards the poles; guard the division so a
    # coordinate near a pole cannot produce an infinite box.
    cosine = max(cos(radians(latitude)), 0.01)
    longitude_delta = latitude_delta / cosine

    return [
        station
        for station in stations
        if latitude - latitude_delta <= station.latitude <= latitude + latitude_delta
        and longitude - longitude_delta <= station.longitude <= longitude + longitude_delta
    ]


def capacity_score(available_trucks: int) -> float:
    """Truck headroom, from 0 to 1, saturating at `SUFFICIENT_AVAILABLE_TRUCKS`.

    Deliberately not linear in the truck count. The difference between one free
    truck and five is a real risk of arriving to find it taken; the difference
    between eighteen and twenty-eight is nothing this fire can use.
    """
    return min(available_trucks, SUFFICIENT_AVAILABLE_TRUCKS) / SUFFICIENT_AVAILABLE_TRUCKS


def score_candidate(
    travel_time: float,
    distance: float,
    available_trucks: int,
    *,
    max_travel_time: float,
    max_distance: float,
    weights: RankingWeights | None = None,
) -> float:
    """Composite rank for one candidate. Lower is better.

    Each term is normalised against the best and worst in this candidate set, so
    the score answers "how does this compare with the other options right now"
    rather than depending on absolute units.

    Distance is one term of three, deliberately. The nearest station wins only
    when nothing else outweighs the difference - a station a kilometre further
    with twice the free trucks and a shorter run on an arterial road is the better
    destination, and this function says so.
    """
    time_penalty = travel_time / max_travel_time if max_travel_time > 0 else 0.0
    distance_penalty = distance / max_distance if max_distance > 0 else 0.0

    # Inverted: adequate trucks reduce the score.
    capacity_relief = capacity_score(available_trucks)

    active = weights or RankingWeights()
    return (
        active.travel_time * time_penalty
        + active.distance * distance_penalty
        + active.capacity * (1.0 - capacity_relief)
    )


class StationSelectionService:
    def __init__(self, db: Session, road_routing: RoadRoutingService | None = None) -> None:
        self.db = db
        self.repository = FireStationRepository(db)
        self.road_routing = road_routing or RoadRoutingService()

    # ------------------------------------------------------------- steps 1-4

    @staticmethod
    def partition(
        stations: list[FireStation],
    ) -> tuple[list[FireStation], list[RejectedStation]]:
        """Steps 2-4: split into candidates and rejections, with reasons.

        Delegates to `FireStation.unmet_requirements`, so the rule that decides
        suitability here is the same one the station list endpoint reports -
        the two can never disagree.
        """
        candidates: list[FireStation] = []
        rejected: list[RejectedStation] = []

        for station in stations:
            reasons = station.unmet_requirements()
            if reasons:
                rejected.append(RejectedStation(station=station, reasons=reasons))
            else:
                candidates.append(station)

        return candidates, rejected

    # --------------------------------------------------------------- step 5

    @staticmethod
    def shortlist(
        latitude: float,
        longitude: float,
        candidates: list[FireStation],
        limit: int = MAX_ROUTED_CANDIDATES,
    ) -> list[FireStation]:
        """The nearest candidates by straight line, for real routing.

        Straight-line distance is only ever a lower bound on the drive, so a
        station far away in a straight line cannot be near by road. That makes
        this a safe way to cut a thousand candidates down to a dozen before
        spending a road measurement on each.
        """
        return sorted(
            candidates,
            key=lambda station: haversine_distance_km(
                latitude, longitude, station.latitude, station.longitude
            ),
        )[:limit]

    def route_by_road(
        self,
        latitude: float,
        longitude: float,
        candidates: list[FireStation],
    ) -> tuple[list[tuple[FireStation, RouteResult]], list[RejectedStation]]:
        """Measure every candidate over real roads, in one request.

        This is what makes the selection a real shortest-path answer rather than
        an estimate: the distances and times ranked here are the ones the
        fire truck will actually drive.

        Returns `([], [])` when the routing provider has nothing to say, so the
        caller can fall back to the graph search.
        """
        rows = self.road_routing.table(
            (latitude, longitude),
            [(station.latitude, station.longitude) for station in candidates],
        )

        routed: list[tuple[FireStation, RouteResult]] = []
        unreachable: list[RejectedStation] = []

        for station, measurement in zip(candidates, rows, strict=False):
            if measurement is None:
                unreachable.append(RejectedStation(station=station, reasons=[], unreachable=True))
                continue

            routed.append(
                (
                    station,
                    RouteResult(
                        # The path itself is fetched only for the station chosen;
                        # ranking needs the cost, not the geometry. These two ids
                        # stand in for endpoints the provider measured between and
                        # are deliberately *not* graph nodes, so anything that draws
                        # a path must check it is traceable before looking it up.
                        path=("source", f"h:{station.id}"),
                        distance=measurement.distance_km,
                        travel_time=measurement.duration_minutes,
                        algorithm_used="OSRM",
                    ),
                )
            )

        return routed, unreachable

    @staticmethod
    def route_to_candidates(
        network: RoadNetwork,
        source_node: str,
        candidates: list[FireStation],
        algorithm: Algorithm,
        weight: EdgeWeight,
    ) -> tuple[list[tuple[FireStation, RouteResult]], list[RejectedStation], str]:
        """Route from the emergency to each candidate over the road network.

        One search per candidate. A single search from the source would settle
        every station at once, but that only pays off with many more candidates
        than a city produces after filtering - and A* stopping early at each
        destination is cheaper here than exploring the whole network once.
        """
        routed: list[tuple[FireStation, RouteResult]] = []
        unreachable: list[RejectedStation] = []
        algorithm_used = ""

        for station in candidates:
            snapped = network.nearest_node(station.latitude, station.longitude)
            route = find_route(
                network.graph,
                source_node,
                snapped.node_id,
                algorithm=algorithm,
                weight=weight,
            )
            algorithm_used = route.algorithm_used

            if not route.found:
                # Real on a road network: a one-way system or a closed road can
                # leave a station with no route to it.
                unreachable.append(RejectedStation(station=station, reasons=[], unreachable=True))
                continue

            routed.append((station, route))

        return routed, unreachable, algorithm_used

    # ------------------------------------------------------------- steps 6-7

    @staticmethod
    def rank(
        routed: list[tuple[FireStation, RouteResult]],
        weights: RankingWeights | None = None,
    ) -> list[RankedStation]:
        """Steps 6-7: order candidates with a min-heap.

        A heap rather than a sort because the caller wants the best first and
        only a few alternatives: `heapify` is O(n), and each pop is O(log n), so
        taking the top k costs O(n + k log n) instead of a full O(n log n) sort.

        The scores are computed first, because every term is normalised against
        the whole candidate set - a candidate cannot be scored in isolation.
        """
        if not routed:
            return []

        max_travel_time = max(route.travel_time for _, route in routed)
        max_distance = max(route.distance for _, route in routed)

        heap: list[tuple[float, int, RankedStation]] = []
        for index, (station, route) in enumerate(routed):
            score = score_candidate(
                travel_time=route.travel_time,
                distance=route.distance,
                available_trucks=station.available_trucks,
                max_travel_time=max_travel_time,
                max_distance=max_distance,
                weights=weights,
            )
            heap.append(
                (
                    score,
                    index,  # deterministic tiebreak, and never compares two dataclasses
                    # (an unsaved Station has id None, which would not sort)
                    RankedStation(
                        station=station,
                        route=route,
                        score=score,
                        travel_time_minutes=route.travel_time,
                        distance_km=route.distance,
                        capacity_score=capacity_score(station.available_trucks),
                    ),
                )
            )

        heapify(heap)
        return [heappop(heap)[2] for _ in range(len(heap))]

    # ------------------------------------------------------------------ all

    def _search(
        self, latitude: float, longitude: float, radius_km: float
    ) -> tuple[list[FireStation], list[FireStation], list[RejectedStation], float | None]:
        """Look for a station to send,  widening until something fits.

        Returns `(nearby, candidates, rejected, radius_used)`; `radius_used` is
        None when the last step searched the whole database.

        Widening is driven by suitable stations, not by stations: a town whose
        only station is full needs the next town, and a search that stops at the
        first non-empty circle would answer "all of them were ruled out" while a
        free truck sits 30 km up the road.

        Every step filters the same list, read once - the table is small enough
        to hold, and re-querying per step would cost more than it saves.
        """
        stations = self.repository.list_ordered()

        ladder: list[float | None] = [radius_km]
        ladder += [step for step in SEARCH_ESCALATION_KM if step > radius_km]
        ladder.append(None)

        nearby: list[FireStation] = []
        rejected: list[RejectedStation] = []

        for attempt in ladder:
            nearby = (
                stations
                if attempt is None
                else within_radius(stations, latitude, longitude, attempt)
            )
            candidates, rejected = self.partition(nearby)

            if candidates:
                if attempt != radius_km:
                    logger.info(
                        "Nothing suitable within %.0f km of (%.4f, %.4f); found "
                        "%d candidate(s) after widening to %s",
                        radius_km,
                        latitude,
                        longitude,
                        len(candidates),
                        f"{attempt:.0f} km" if attempt else "the whole database",
                    )
                return nearby, candidates, rejected, attempt

        return nearby, [], rejected, None

    def select(
        self,
        latitude: float,
        longitude: float,
        *,
        priority: EmergencyPriority | None = None,
        algorithm: Algorithm = Algorithm.AUTOMATIC,
        weight: EdgeWeight = EdgeWeight.TRAVEL_TIME,
        radius_km: float = DEFAULT_SEARCH_RADIUS_KM,
        max_alternatives: int = 5,
    ) -> SelectionResult:
        """Run the whole pipeline for one emergency.

        Defaults to minimising travel time: for a fire truck the question is how
        soon the crew reaches the fire, not how few kilometres the vehicle covers.

        `priority` shifts the ranking weights - see `PRIORITY_WEIGHTS`.
        """
        if not 0 < radius_km <= MAX_SEARCH_RADIUS_KM:
            raise BadRequestError(f"Search radius must be between 0 and {MAX_SEARCH_RADIUS_KM} km")

        nearby, candidates, rejected, used_radius = self._search(latitude, longitude, radius_km)

        if not candidates:
            logger.info(
                "No suitable station within %.0f km of (%.4f, %.4f)",
                radius_km,
                latitude,
                longitude,
            )
            return SelectionResult(
                selected=None,
                alternatives=[],
                rejected=rejected,
                algorithm_used="",
                network=None,
                source_latitude=latitude,
                source_longitude=longitude,
                source_snap_distance_km=0.0,
                considered=len(nearby),
                search_radius_km=used_radius,
            )

        # The network must cover the emergency and every candidate, or a route
        # could run off the edge of the graph. Built from the shortlist, since
        # only those are ever routed on it.
        shortlist_for_network = self.shortlist(latitude, longitude, candidates)
        points = [(latitude, longitude)] + [
            (h.latitude, h.longitude) for h in shortlist_for_network
        ]
        network = road_network_cache.get(points)
        source = network.nearest_node(latitude, longitude)

        # The requested algorithm decides: it is what the dispatcher chose, and
        # the response names the search that ran (AUTOMATIC resolves to A* or
        # Dijkstra, never to something else). The routing provider still draws
        # the selected route and reports its real figures, in the endpoint.
        shortlist = self.shortlist(latitude, longitude, candidates)
        routed, unreachable, algorithm_used = self.route_to_candidates(
            network, source.node_id, shortlist, algorithm, weight
        )

        if not routed:
            # The graph reached none of them, so ask the provider instead. Only
            # then does a result name OSRM rather than the requested search.
            road_routed, road_unreachable = self.route_by_road(latitude, longitude, shortlist)
            if road_routed:
                routed, unreachable, algorithm_used = (road_routed, road_unreachable, "OSRM")

        ranked = self.rank(routed, weights_for(priority))

        return SelectionResult(
            selected=ranked[0] if ranked else None,
            alternatives=ranked[1 : 1 + max_alternatives],
            rejected=rejected + unreachable,
            algorithm_used=algorithm_used,
            network=network,
            source_latitude=latitude,
            source_longitude=longitude,
            source_snap_distance_km=source.snap_distance_km,
            considered=len(nearby),
            search_radius_km=used_radius,
        )
