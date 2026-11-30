"""Chooses which search to run.

Backs the "Routing Algorithm" selector the page will offer - Automatic,
Dijkstra, A* - so the choice is made in one place rather than by a caller
branching on a string.
"""

from enum import StrEnum

from app.algorithms.astar import astar, max_edge_speed_kmh
from app.algorithms.dijkstra import EdgeWeight, dijkstra
from app.algorithms.graph import Graph, NodeId
from app.algorithms.route_result import RouteResult


class Algorithm(StrEnum):
    """A routing algorithm a caller can request."""

    AUTOMATIC = "AUTOMATIC"
    """Let the system choose. Never appears in a result."""

    DIJKSTRA = "DIJKSTRA"
    A_STAR = "A_STAR"


def choose_algorithm(graph: Graph, weight: EdgeWeight) -> Algorithm:
    """Resolve `AUTOMATIC` to the algorithm that will actually run.

    A* is preferred: with an admissible heuristic it returns the same route as
    Dijkstra while expanding no more nodes, and usually far fewer.

    The exception is minimising travel time on a graph with no timed edges.
    There is no honest way to turn a distance into a time bound, so the
    heuristic would be zero - which *is* Dijkstra, with the extra cost of
    evaluating it. Run Dijkstra directly instead.
    """
    if weight is EdgeWeight.TRAVEL_TIME and max_edge_speed_kmh(graph) <= 0:
        return Algorithm.DIJKSTRA
    return Algorithm.A_STAR


def find_route(
    graph: Graph,
    source: NodeId,
    destination: NodeId,
    *,
    algorithm: Algorithm = Algorithm.AUTOMATIC,
    weight: EdgeWeight = EdgeWeight.DISTANCE,
    max_speed_kmh: float | None = None,
) -> RouteResult:
    """Find a route using the requested algorithm.

    The returned `algorithm_used` always names the search that actually ran,
    never `AUTOMATIC` - so a stored route stays traceable to the logic that
    produced it, which is the whole reason the column exists.
    """
    resolved = choose_algorithm(graph, weight) if algorithm is Algorithm.AUTOMATIC else algorithm

    if resolved is Algorithm.DIJKSTRA:
        return dijkstra(graph, source, destination, weight=weight)

    return astar(graph, source, destination, weight=weight, max_speed_kmh=max_speed_kmh)
