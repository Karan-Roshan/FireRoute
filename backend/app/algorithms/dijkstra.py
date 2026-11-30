"""Dijkstra's shortest-path search over the road network.

Operates on the `Graph` adjacency list and its edge weights - the surveyed road
distance and travel time. It never measures the straight line between two sets
of coordinates: a route is the sum of the road segments actually traversed, so
a station one kilometre away across a river is correctly reported as five
kilometres by road, or unreachable.

Standard library only, like the rest of this package.
"""

import heapq
from enum import StrEnum

from app.algorithms.graph import Edge, Graph, NodeId, UnknownNodeError
from app.algorithms.route_result import RouteResult, reconstruct_path

ALGORITHM_NAME = "DIJKSTRA"
"""Recorded on every result. Matches `AlgorithmType.DIJKSTRA` in the domain enums."""


class EdgeWeight(StrEnum):
    """Which edge cost the search minimises.

    Both totals are reported either way; this only decides what "shortest"
    means. They genuinely differ: the shortest road route can be slower than a
    longer one on a clear arterial, which is usually what a fire truck wants.
    """

    DISTANCE = "distance"
    """Minimise kilometres travelled."""

    TRAVEL_TIME = "travel_time"
    """Minimise minutes travelled - the fastest route."""


def _cost_of(edge: Edge, weight: EdgeWeight) -> float:
    return edge.distance if weight is EdgeWeight.DISTANCE else edge.travel_time


def dijkstra(
    graph: Graph,
    source: NodeId,
    destination: NodeId,
    *,
    weight: EdgeWeight = EdgeWeight.DISTANCE,
) -> RouteResult:
    """Find the cheapest route from `source` to `destination`.

    Uses a binary min-heap as the priority queue, always expanding the closest
    unsettled node. Because every edge weight is non-negative - enforced by
    `Edge` itself - the first time a node is popped, its cost is final, which is
    what makes the search correct and lets it stop early at the destination.

    A `parents` map records, for each settled node, the node it was reached from
    and the exact edge used. Storing the edge rather than just the predecessor
    matters: with parallel edges between the same pair of nodes, only the edge
    knows which of them the route actually took, and therefore what the other
    weight along that route sums to.

    Raises `UnknownNodeError` if either endpoint is not on the network - asking
    for a route from a place that does not exist is a different thing from
    finding no route, and returning "not found" would hide the typo.

    Returns `RouteResult.not_found(...)` when both endpoints exist but no path
    connects them.

    Time complexity: O((V + E) log V). See `complexity()`.
    """
    # Fail fast on unknown endpoints, before any work.
    for endpoint in (source, destination):
        if not graph.has_node(endpoint):
            raise UnknownNodeError(f"Node {endpoint!r} is not in the graph")

    if source == destination:
        # A degenerate but legitimate query: the fire truck is already there.
        return RouteResult(
            path=(source,),
            distance=0.0,
            travel_time=0.0,
            algorithm_used=ALGORITHM_NAME,
            nodes_explored=1,
        )

    best_cost: dict[NodeId, float] = {source: 0.0}
    parents: dict[NodeId, tuple[NodeId, Edge]] = {}
    settled: set[NodeId] = set()

    # (cost, node). The node id breaks ties deterministically and keeps the heap
    # from ever having to compare two Edge objects.
    queue: list[tuple[float, NodeId]] = [(0.0, source)]

    while queue:
        cost, node = heapq.heappop(queue)

        # Lazy deletion. A binary heap has no decrease-key, so an improved cost
        # is pushed as a new entry and the stale one is skipped here. Java's
        # PriorityQueue needs the same treatment, for the same reason.
        if node in settled:
            continue
        settled.add(node)

        # Every remaining node costs at least this much, so nothing can improve
        # on the destination now.
        if node == destination:
            break

        for edge in graph.get_neighbors(node):
            neighbor = edge.destination
            if neighbor in settled:
                continue

            candidate = cost + _cost_of(edge, weight)
            if candidate < best_cost.get(neighbor, float("inf")):
                best_cost[neighbor] = candidate
                parents[neighbor] = (node, edge)
                heapq.heappush(queue, (candidate, neighbor))

    if destination not in settled:
        # Both endpoints exist, but the network does not connect them - a
        # one-way system or a closed road can genuinely strand a station.
        return RouteResult.not_found(ALGORITHM_NAME, nodes_explored=len(settled))

    path, distance, travel_time = reconstruct_path(parents, source, destination)

    return RouteResult(
        path=path,
        distance=distance,
        travel_time=travel_time,
        algorithm_used=ALGORITHM_NAME,
        nodes_explored=len(settled),
    )


def complexity() -> str:
    """Time and space complexity, for documentation and tests.

    V = nodes, E = directed edges.

    Time: O((V + E) log V)
        Each node is settled once, and each settled node pops from the heap:
        O(V log V). Each edge is relaxed once and may push a new entry:
        O(E log V). Lazy deletion lets the heap hold up to O(E) entries, but
        log E <= log V^2 = 2 log V, so the bound is unchanged.

        On a road network E is O(V) - an intersection has three or four exits,
        not thousands - so in practice this behaves as O(V log V).

    Space: O(V + E)
        O(V) for the cost, parent and settled structures, and up to O(E) heap
        entries under lazy deletion.
    """
    return "O((V + E) log V)"
