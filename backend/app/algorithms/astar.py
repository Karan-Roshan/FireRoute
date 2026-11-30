"""A* shortest-path search over the road network.

    f(n) = g(n) + h(n)

where `g(n)` is the actual cost of the road segments travelled from the source
to `n`, and `h(n)` estimates the cost still to go, from the great-circle
distance between `n` and the goal.

A* is Dijkstra plus that estimate. Dijkstra expands whatever is cheapest so far
and therefore spreads outward in every direction, including away from the goal;
A* prefers nodes that also *look* close to the destination, so it walks towards
it and leaves most of the map untouched.

Standard library only, like the rest of this package.
"""

import heapq
from collections.abc import Callable

from app.algorithms.dijkstra import EdgeWeight, _cost_of
from app.algorithms.geo import haversine_distance_km
from app.algorithms.graph import Graph, NodeId, UnknownNodeError
from app.algorithms.route_result import RouteResult, reconstruct_path

ALGORITHM_NAME = "A_STAR"
"""Recorded on every result. Matches `AlgorithmType.A_STAR` in the domain enums."""


def max_edge_speed_kmh(graph: Graph) -> float:
    """Fastest implied speed on any segment in the graph, in km/h.

    Used to convert a straight-line distance into a lower bound on travel time.
    It must be an upper bound on every edge's speed: dividing by anything slower
    would produce a time estimate that *over*-states what is really needed, and
    an over-estimating heuristic silently costs A* its optimality.

    Returns 0.0 for a graph with no timed edges, which callers treat as "no
    usable heuristic".
    """
    speeds = [edge.average_speed_kmh for _, edge in graph.edges()]
    return max(speeds, default=0.0)


def build_heuristic(
    graph: Graph,
    goal: NodeId,
    weight: EdgeWeight,
    max_speed_kmh: float | None = None,
) -> Callable[[NodeId], float]:
    """Build `h(n)` for the given cost measure.

    **Minimising distance.** `h(n)` is the Haversine distance from `n` to the
    goal. A road can only be longer than the straight line between its ends, so
    this never over-estimates.

    **Minimising travel time.** The same distance divided by the fastest speed
    anywhere in the graph, converted to minutes. No route can beat travelling
    the straight-line distance at the network's top speed, so again this never
    over-estimates.

    Both are also *consistent* (`h(n) <= cost(n, m) + h(m)`), which follows from
    the triangle inequality on great-circle distance. Consistency is what lets
    the search settle each node once and stop at the goal, exactly as Dijkstra
    does.

    When no admissible estimate is available - a graph with no timed edges - the
    heuristic is zero. A* with `h = 0` *is* Dijkstra: slower, still correct.
    """
    goal_node = graph.get_node(goal)
    if goal_node is None:
        raise UnknownNodeError(f"Node {goal!r} is not in the graph")

    goal_latitude, goal_longitude = goal_node.latitude, goal_node.longitude

    def straight_line_km(node_id: NodeId) -> float:
        node = graph.get_node(node_id)
        if node is None:
            raise UnknownNodeError(f"Node {node_id!r} is not in the graph")
        return haversine_distance_km(node.latitude, node.longitude, goal_latitude, goal_longitude)

    if weight is EdgeWeight.DISTANCE:
        return straight_line_km

    speed = max_speed_kmh if max_speed_kmh is not None else max_edge_speed_kmh(graph)
    if speed <= 0:
        # Nothing admissible can be said about time; fall back to Dijkstra.
        return lambda _node_id: 0.0

    minutes_per_km = 60.0 / speed
    return lambda node_id: straight_line_km(node_id) * minutes_per_km


def astar(
    graph: Graph,
    source: NodeId,
    destination: NodeId,
    *,
    weight: EdgeWeight = EdgeWeight.DISTANCE,
    max_speed_kmh: float | None = None,
) -> RouteResult:
    """Find the cheapest route from `source` to `destination` using A*.

    Explores the road network by its edge weights, exactly as Dijkstra does -
    the heuristic only changes the *order* nodes are visited, never which edges
    exist or what they cost. Given an admissible heuristic the answer is
    identical to Dijkstra's; the tests assert that on every graph they build.

    Raises `UnknownNodeError` if either endpoint is not on the network, and
    returns `RouteResult.not_found(...)` when both exist but nothing connects
    them - the same contract as `dijkstra`.

    Time complexity: O((V + E) log V) worst case, the same bound as Dijkstra.
    See `complexity()`.
    """
    for endpoint in (source, destination):
        if not graph.has_node(endpoint):
            raise UnknownNodeError(f"Node {endpoint!r} is not in the graph")

    if source == destination:
        return RouteResult(
            path=(source,),
            distance=0.0,
            travel_time=0.0,
            algorithm_used=ALGORITHM_NAME,
            nodes_explored=1,
        )

    heuristic = build_heuristic(graph, destination, weight, max_speed_kmh)

    best_cost: dict[NodeId, float] = {source: 0.0}  # g(n)
    parents: dict[NodeId, tuple[NodeId, object]] = {}
    settled: set[NodeId] = set()

    # (f, node). The node id breaks ties deterministically.
    queue: list[tuple[float, NodeId]] = [(heuristic(source), source)]

    while queue:
        _f, node = heapq.heappop(queue)

        # Lazy deletion: a binary heap has no decrease-key, so an improved cost
        # is pushed as a new entry and the stale one is skipped here.
        if node in settled:
            continue
        settled.add(node)

        if node == destination:
            break

        g_current = best_cost[node]

        for edge in graph.get_neighbors(node):
            neighbor = edge.destination
            if neighbor in settled:
                continue

            g_candidate = g_current + _cost_of(edge, weight)
            if g_candidate < best_cost.get(neighbor, float("inf")):
                best_cost[neighbor] = g_candidate
                parents[neighbor] = (node, edge)
                # f = g + h: cost so far, plus the optimistic cost still to go.
                heapq.heappush(queue, (g_candidate + heuristic(neighbor), neighbor))

    if destination not in settled:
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

    Time: O((V + E) log V), the same worst-case bound as Dijkstra.
        The heuristic changes the order nodes come off the heap, never how many
        exist. With `h = 0` A* degenerates to Dijkstra and expands the same
        nodes; with a perfect heuristic it expands only the nodes on the answer.
        Real road networks sit between those, and the win is large in practice
        because a geographic estimate rules out everything pointing away from
        the goal.

        Each call adds O(V) heuristic evaluations, each O(1).

    Space: O(V + E), as Dijkstra.
    """
    return "O((V + E) log V)"
