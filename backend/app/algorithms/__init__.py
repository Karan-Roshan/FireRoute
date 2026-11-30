"""Data structures and algorithms for the road network.

Deliberately free of FastAPI, SQLAlchemy and Pydantic - this package imports
only the standard library, so it can be unit-tested in isolation and reused
outside a web request. `tests/test_graph.py` asserts that independence, so it
cannot erode by accident.

The graph models **roads**, not straight lines between places: an edge is a road
segment with its own surveyed distance and travel time. `Node.straight_line_distance_km`
exists for heuristics and sanity checks, never as a substitute for an edge weight.

`dijkstra` and `astar` search the network by its edge weights, minimising either
road distance or travel time, and return a `RouteResult`. `find_route` picks
between them; with `Algorithm.AUTOMATIC` it resolves to whichever suits the
graph, and the result always names the search that actually ran.
"""

from app.algorithms.astar import astar, build_heuristic, max_edge_speed_kmh
from app.algorithms.dijkstra import EdgeWeight, dijkstra
from app.algorithms.geo import EARTH_RADIUS_KM, haversine_distance_km
from app.algorithms.graph import (
    DuplicateNodeError,
    Edge,
    Graph,
    GraphError,
    Node,
    NodeId,
    UnknownNodeError,
)
from app.algorithms.route_finder import Algorithm, choose_algorithm, find_route
from app.algorithms.route_result import RouteResult

__all__ = [
    "Graph",
    "Node",
    "Edge",
    "NodeId",
    "RouteResult",
    "dijkstra",
    "astar",
    "find_route",
    "Algorithm",
    "choose_algorithm",
    "EdgeWeight",
    "build_heuristic",
    "max_edge_speed_kmh",
    "GraphError",
    "DuplicateNodeError",
    "UnknownNodeError",
    "haversine_distance_km",
    "EARTH_RADIUS_KM",
]
