"""The main route API.

    source location -> nearby stations -> availability -> facilities
        -> route over the road network (Dijkstra / A*) -> rank -> select
        -> distance and ETA -> response

One call does the whole thing, because every step depends on the one before it
and a client that made them separately could only get them out of step.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.algorithms import Algorithm, EdgeWeight
from app.db.database import get_db
from app.exceptions.api_exceptions import (
    BadRequestError,
    NoReachableStationError,
    NoStationsFoundError,
    NoSuitableStationError,
)
from app.schemas.common import ApiResponse
from app.schemas.fire_station import UnmetRequirementResponse
from app.schemas.route import (
    ALGORITHM_LABELS,
    AlternativeStation,
    IncidentLocation,
    RejectedStation,
    RouteFindRequest,
    RouteFindResponse,
    StationView,
)
from app.services.road_routing_service import RoadRoutingService
from app.services.station_selection_service import (
    RankedStation,
    SelectionResult,
    StationSelectionService,
)

router = APIRouter(prefix="/route", tags=["route"])


def get_service(db: Session = Depends(get_db)) -> StationSelectionService:
    return StationSelectionService(db)


def get_road_routing() -> RoadRoutingService:
    return RoadRoutingService()


def _parse_algorithm(value: str) -> Algorithm:
    try:
        return Algorithm(value.upper())
    except ValueError:
        raise BadRequestError(
            f"Unknown algorithm {value!r}. Choose one of: "
            f"{', '.join(member.value for member in Algorithm)}",
            code="UNKNOWN_ALGORITHM",
        ) from None


def _parse_weight(value: str) -> EdgeWeight:
    try:
        return EdgeWeight(value.lower())
    except ValueError:
        raise BadRequestError(
            f"Unknown optimisation target {value!r}. Choose 'travel_time' or 'distance'.",
            code="UNKNOWN_OPTIMISATION",
        ) from None


def _rejection_details(result: SelectionResult) -> dict:
    """Rejections in a form an error body can carry.

    Attached to the failure so a caller learns *which* stations were ruled out
    and why, instead of only that none qualified.
    """
    return {
        "rejected": [
            {
                "id": item.station.id,
                "name": item.station.name,
                "availableTrucks": item.station.available_trucks,
                "reasons": [reason.value for reason in item.reasons],
                "unreachable": item.unreachable,
            }
            for item in result.rejected
        ],
        "considered": result.considered,
    }


def _anchor(
    path: list[tuple[float, float]],
    source: tuple[float, float],
    destination: tuple[float, float],
) -> list[tuple[float, float]]:
    """Tie a road path to the real endpoints.

    Both geometry sources land near the places rather than on them: the graph
    path runs between grid intersections, and a routing provider snaps to the
    nearest routable road. Either way the drawn line would start and finish
    metres from the markers, which reads as a bug on the map. Adding the true
    positions closes that gap, and represents the last few metres from the road
    to the fire truck and to the station door.
    """
    coordinates: list[tuple[float, float]] = []
    if not path or path[0] != source:
        coordinates.append(source)
    coordinates.extend(path)
    if not path or path[-1] != destination:
        coordinates.append(destination)
    return coordinates


def _route_coordinates(ranked: RankedStation, result: SelectionResult) -> list[tuple[float, float]]:
    """The graph path, as a drawable polyline.

    Only routes the graph search produced can be traced through it. When the
    routing provider measured the candidates instead, their paths are the
    placeholder endpoints `route_by_road` records - geometry is fetched only for
    the station actually chosen - and there is nothing to look up. The line
    then degrades to the two real endpoints rather than failing the dispatch,
    which is the same shape a caller already receives for a route of one hop.
    """
    network = result.network
    traceable = network is not None and all(
        network.graph.has_node(node_id) for node_id in ranked.route.path
    )
    return _anchor(
        ranked.route.coordinates(network.graph) if traceable else [],
        (result.source_latitude, result.source_longitude),
        (ranked.station.latitude, ranked.station.longitude),
    )


def _alternative(ranked: RankedStation, result: SelectionResult) -> AlternativeStation:
    return AlternativeStation(
        station=StationView.from_station(ranked.station),
        distance=round(ranked.distance_km, 2),
        estimated_time=round(ranked.eta_minutes, 1),
        score=round(ranked.score, 4),
        route_coordinates=_route_coordinates(ranked, result),
    )


@router.post(
    "/find",
    response_model=ApiResponse[RouteFindResponse],
    summary="Find the best station and the route to it",
)
def find_route(
    payload: RouteFindRequest,
    service: StationSelectionService = Depends(get_service),
    road_routing: RoadRoutingService = Depends(get_road_routing),
) -> ApiResponse[RouteFindResponse]:
    """Run the full dispatch pipeline for one emergency.

    A station is never chosen for being closest: one with no free available truck,
    is rejected however near it is.

    Failures are distinguished so a caller can act on them, each with a stable
    `code`:

    | Situation | Status | Code |
    | --------- | ------ | ---- |
    | Coordinates out of range | 422 | `VALIDATION_FAILED` |
    | Unknown algorithm | 400 | `UNKNOWN_ALGORITHM` |
    | No stations on file at all | 404 | `NO_STATIONS_IN_RANGE` |
    | All stations unsuitable | 409 | `NO_SUITABLE_STATION` |
    | None reachable by road | 409 | `NO_REACHABLE_STATION` |
    | Anything unforeseen | 500 | `INTERNAL_ERROR` |
    """
    algorithm = _parse_algorithm(payload.algorithm)
    weight = _parse_weight(payload.optimise_for)

    result = service.select(
        latitude=payload.source_latitude,
        longitude=payload.source_longitude,
        priority=payload.priority,
        algorithm=algorithm,
        weight=weight,
        radius_km=payload.radius_km,
        max_alternatives=payload.max_alternatives,
    )

    if result.selected is None:
        if result.considered == 0:
            # The search widens to the whole database before giving up, so this
            # is not "nothing nearby" - it is nothing at all on file.
            raise NoStationsFoundError(
                "No stations are on file to route to. Import a station dataset "
                "before dispatching.",
                details={"considered": 0},
            )

        # Suitable stations existed but the road network reached none of them -
        # a different problem from all of them being full.
        if any(item.unreachable for item in result.rejected):
            raise NoReachableStationError(
                "Suitable stations were found, but no route reaches any of them.",
                details=_rejection_details(result),
            )

        raise NoSuitableStationError(
            f"All {result.considered} stations in range were ruled out - no free "
            "available truck.",
            details=_rejection_details(result),
        )

    selected = result.selected

    # Ranking is done. Now fetch real street geometry for the one route that will
    # be driven - the graph decided *where* to go, a routing provider draws *how*.
    # A failure here degrades the map line, never the dispatch.
    road_route = road_routing.route(
        result.source_latitude,
        result.source_longitude,
        selected.station.latitude,
        selected.station.longitude,
    )

    if road_route is not None:
        route_coordinates = _anchor(
            road_route.coordinates,
            (result.source_latitude, result.source_longitude),
            (selected.station.latitude, selected.station.longitude),
        )
        route_source = road_route.provider
        follows_real_roads = True
        # Report the real figures for the selected route: they are what the crew
        # will actually drive. Alternatives keep their graph estimates, which is
        # why `routeSource` is reported alongside them.
        distance = round(road_route.distance_km, 2)
        estimated_time = round(road_route.duration_minutes, 1)
    else:
        route_coordinates = _route_coordinates(selected, result)
        route_source = result.network_source
        follows_real_roads = False
        distance = round(selected.distance_km, 2)
        estimated_time = round(selected.eta_minutes, 1)

    body = RouteFindResponse(
        incident_location=IncidentLocation(
            latitude=result.source_latitude,
            longitude=result.source_longitude,
            snapped_to_road_km=round(result.source_snap_distance_km, 3),
        ),
        selected_station=StationView.from_station(selected.station),
        distance=distance,
        estimated_time=estimated_time,
        algorithm=ALGORITHM_LABELS.get(result.algorithm_used, result.algorithm_used),
        route_coordinates=route_coordinates,
        route_source=route_source,
        follows_real_roads=follows_real_roads,
        alternative_stations=[_alternative(ranked, result) for ranked in result.alternatives],
        rejected_stations=[
            RejectedStation(
                station=StationView.from_station(item.station),
                reasons=[UnmetRequirementResponse.from_requirement(r) for r in item.reasons],
                unreachable=item.unreachable,
            )
            for item in result.rejected
        ],
        priority=payload.priority,
        considered=result.considered,
        search_radius_km=result.search_radius_km,
        candidate_count=len(result.alternatives) + 1,
        rejected_count=len(result.rejected),
        road_network=result.network_source,
    )

    return ApiResponse.ok(body, message=f"Route found to {selected.station.name}")
