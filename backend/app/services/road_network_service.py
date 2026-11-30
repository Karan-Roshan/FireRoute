"""Builds the road graph that routing runs over, and splices places onto it.

**What this is.** A modelled street network: a grid of roads across the served
area, with arterial routes every few blocks and slower local streets between
them. Travel follows those segments, so a route is a sequence of real turns -
never the straight line between two coordinates.

**What this is not.** Surveyed road geometry. A deployment would load OpenStreetMap
extracts here instead; `build_graph` is the only function that would change, and
everything downstream - snapping, routing, ranking - already works off the
`Graph` interface rather than off this generator.

The distinction matters and is deliberately visible: `RoadNetwork.source` names
which one produced the graph, and it is reported in the API response.
"""

import logging
import threading
from dataclasses import dataclass

from app.algorithms import Graph, Node, NodeId, haversine_distance_km

logger = logging.getLogger(__name__)

# Grid spacing in degrees. ~0.005 deg is roughly 550 m - a city block or two,
# fine enough that snapping a station to the network moves it only metres.
DEFAULT_SPACING_DEGREES = 0.005

# Every Nth line is an arterial road. Mixing road classes is what makes the
# fastest route differ from the shortest one - otherwise every path of equal
# length would also take equal time, and choosing by time would be pointless.
ARTERIAL_EVERY = 4
ARTERIAL_SPEED_KMH = 45.0
LOCAL_SPEED_KMH = 22.0

# Padding around the served area so a point near the edge still has network
# around it to route through.
BOUNDS_PADDING_DEGREES = 0.02

# The mesh grows with the *area* it covers, so a search that reaches a station
# 200 km away would ask for millions of nodes at city spacing - minutes to build
# and far more memory than the answer is worth. Past this many lines per side the
# grid is coarsened instead. The detail given up is detail a long transfer never
# depended on: over that distance the route is decided by which arterial road it
# takes, not by which side street it starts on.
MAX_GRID_LINES = 250


@dataclass(frozen=True, slots=True)
class SnappedPoint:
    """A place joined onto the network at its nearest intersection."""

    node_id: NodeId
    latitude: float
    longitude: float
    snap_distance_km: float
    """How far the place sits from the network node standing in for it.

    Reported rather than hidden: a large value means the network does not cover
    this location well, and any route through it is correspondingly approximate.
    """


@dataclass
class RoadNetwork:
    """A built graph plus the metadata needed to reason about it."""

    graph: Graph
    source: str
    spacing_degrees: float

    def nearest_node(self, latitude: float, longitude: float) -> SnappedPoint:
        """Find the network node standing in for a coordinate.

        Linear scan. On a grid this could be arithmetic, but a real network
        loaded from OSM has no such structure, so the honest implementation is
        the one that will still work then.
        """
        best_id: NodeId | None = None
        best_distance = float("inf")

        for node in self.graph.nodes():
            distance = haversine_distance_km(latitude, longitude, node.latitude, node.longitude)
            if distance < best_distance:
                best_distance = distance
                best_id = node.id

        if best_id is None:
            raise ValueError("Road network is empty; cannot snap a point onto it")

        node = self.graph.get_node(best_id)
        return SnappedPoint(
            node_id=best_id,
            latitude=node.latitude,
            longitude=node.longitude,
            snap_distance_km=best_distance,
        )


def _speed_for(row: int, column: int, is_horizontal: bool) -> float:
    """Arterial where the line index is a multiple of ARTERIAL_EVERY."""
    line_index = row if is_horizontal else column
    return ARTERIAL_SPEED_KMH if line_index % ARTERIAL_EVERY == 0 else LOCAL_SPEED_KMH


def build_graph(
    min_latitude: float,
    max_latitude: float,
    min_longitude: float,
    max_longitude: float,
    spacing_degrees: float = DEFAULT_SPACING_DEGREES,
) -> Graph:
    """Build a grid road network across a bounding box.

    Every segment is two-way and carries its own distance and travel time. The
    distance is the real great-circle length of that one segment; the *detour*
    emerges from the topology, because travel has to follow the grid rather than
    cut across it.
    """
    if min_latitude > max_latitude or min_longitude > max_longitude:
        raise ValueError("Bounding box is inverted")
    if spacing_degrees <= 0:
        raise ValueError("Grid spacing must be positive")

    rows = int((max_latitude - min_latitude) / spacing_degrees) + 1
    columns = int((max_longitude - min_longitude) / spacing_degrees) + 1

    graph = Graph()
    for row in range(rows):
        for column in range(columns):
            graph.add_node(
                Node(
                    f"r{row}c{column}",
                    min_latitude + row * spacing_degrees,
                    min_longitude + column * spacing_degrees,
                )
            )

    for row in range(rows):
        for column in range(columns):
            current = graph.get_node(f"r{row}c{column}")

            # East along a horizontal street.
            if column + 1 < columns:
                neighbor = graph.get_node(f"r{row}c{column + 1}")
                km = haversine_distance_km(
                    current.latitude, current.longitude, neighbor.latitude, neighbor.longitude
                )
                speed = _speed_for(row, column, is_horizontal=True)
                graph.add_edge(
                    current.id,
                    neighbor.id,
                    distance=km,
                    travel_time=km / speed * 60.0,
                    bidirectional=True,
                )

            # North along a vertical street.
            if row + 1 < rows:
                neighbor = graph.get_node(f"r{row + 1}c{column}")
                km = haversine_distance_km(
                    current.latitude, current.longitude, neighbor.latitude, neighbor.longitude
                )
                speed = _speed_for(row, column, is_horizontal=False)
                graph.add_edge(
                    current.id,
                    neighbor.id,
                    distance=km,
                    travel_time=km / speed * 60.0,
                    bidirectional=True,
                )

    logger.info(
        "Built road network: %d nodes, %d edges, spacing %.4f deg",
        graph.node_count,
        graph.edge_count,
        spacing_degrees,
    )
    return graph


def spacing_for_span(
    span_degrees: float, spacing_degrees: float = DEFAULT_SPACING_DEGREES
) -> float:
    """Grid spacing for an area that size, never finer than asked for.

    City spacing over a city is a few thousand nodes; the same spacing over half
    a state is millions. Coarsening keeps a long-distance search buildable - see
    `MAX_GRID_LINES`.
    """
    if span_degrees <= 0:
        return spacing_degrees
    return max(spacing_degrees, span_degrees / MAX_GRID_LINES)


def build_for_points(
    points: list[tuple[float, float]],
    spacing_degrees: float = DEFAULT_SPACING_DEGREES,
) -> RoadNetwork:
    """Build a network covering every supplied coordinate, with padding."""
    if not points:
        raise ValueError("Cannot build a road network with no points to cover")

    latitudes = [latitude for latitude, _ in points]
    longitudes = [longitude for _, longitude in points]

    min_latitude = min(latitudes) - BOUNDS_PADDING_DEGREES
    max_latitude = max(latitudes) + BOUNDS_PADDING_DEGREES
    min_longitude = min(longitudes) - BOUNDS_PADDING_DEGREES
    max_longitude = max(longitudes) + BOUNDS_PADDING_DEGREES

    spacing = spacing_for_span(
        max(max_latitude - min_latitude, max_longitude - min_longitude), spacing_degrees
    )
    if spacing != spacing_degrees:
        logger.info(
            "Area spans %.2f deg; coarsening the grid from %.4f to %.4f deg",
            max(max_latitude - min_latitude, max_longitude - min_longitude),
            spacing_degrees,
            spacing,
        )

    graph = build_graph(
        min_latitude=min_latitude,
        max_latitude=max_latitude,
        min_longitude=min_longitude,
        max_longitude=max_longitude,
        spacing_degrees=spacing,
    )
    return RoadNetwork(graph=graph, source="modelled-grid", spacing_degrees=spacing)


class RoadNetworkCache:
    """Builds each network once and reuses it.

    A grid over a city is thousands of nodes; rebuilding it per request would
    dominate the cost of the search it exists to serve. Keyed by the rounded
    bounding box, so a fire truck moving a few hundred metres reuses the network
    rather than triggering a rebuild.
    """

    def __init__(self) -> None:
        self._networks: dict[tuple, RoadNetwork] = {}
        self._lock = threading.Lock()

    @staticmethod
    def _key(points: list[tuple[float, float]], spacing: float) -> tuple:
        latitudes = [latitude for latitude, _ in points]
        longitudes = [longitude for _, longitude in points]
        return (
            round(min(latitudes), 2),
            round(max(latitudes), 2),
            round(min(longitudes), 2),
            round(max(longitudes), 2),
            spacing,
        )

    def get(
        self,
        points: list[tuple[float, float]],
        spacing_degrees: float = DEFAULT_SPACING_DEGREES,
    ) -> RoadNetwork:
        key = self._key(points, spacing_degrees)
        with self._lock:
            network = self._networks.get(key)
            if network is None:
                network = build_for_points(points, spacing_degrees)
                self._networks[key] = network
            return network

    def clear(self) -> None:
        with self._lock:
            self._networks.clear()


road_network_cache = RoadNetworkCache()
"""Process-wide cache, shared by every request."""
