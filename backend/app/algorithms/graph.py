"""Road network as a directed graph with an adjacency list.

The graph models **roads**, not straight lines between places. A node is a point
on the network - an intersection, or a place snapped onto one - and an edge is a
road segment joining two of them. Two stations a kilometre apart in a straight
line may be five kilometres apart by road, or unreachable from one another; only
the edges say which.

Nothing here imports FastAPI, SQLAlchemy or Pydantic, and nothing here knows the
frontend exists. The whole package depends on the standard library alone, so it
can be unit-tested in isolation and reused anywhere.
"""

from collections.abc import Iterator
from dataclasses import dataclass, field

from app.algorithms.geo import haversine_distance_km

NodeId = str
"""Identifier for a point on the network.

Strings so callers can namespace what a node represents - `"n:1042"` for an
intersection, `"h:3"` for a station, `"src"` for an emergency's origin -
without a second lookup table.
"""

MIN_LATITUDE, MAX_LATITUDE = -90.0, 90.0
MIN_LONGITUDE, MAX_LONGITUDE = -180.0, 180.0


class GraphError(Exception):
    """Base class for graph construction errors."""


class DuplicateNodeError(GraphError):
    """A node id was added twice."""


class UnknownNodeError(GraphError):
    """An operation referenced a node that is not in the graph."""


@dataclass(frozen=True, slots=True)
class Node:
    """A point on the road network, with its geographic position.

    Frozen: a node's identity and position are fixed once it is in the graph,
    so the adjacency list can never be left pointing at a moved or renamed node.
    """

    id: NodeId
    latitude: float
    longitude: float

    def __post_init__(self) -> None:
        if not self.id:
            raise ValueError("Node id must not be empty")
        if not MIN_LATITUDE <= self.latitude <= MAX_LATITUDE:
            raise ValueError(
                f"Latitude {self.latitude} is outside "
                f"[{MIN_LATITUDE}, {MAX_LATITUDE}] for node {self.id!r}"
            )
        if not MIN_LONGITUDE <= self.longitude <= MAX_LONGITUDE:
            raise ValueError(
                f"Longitude {self.longitude} is outside "
                f"[{MIN_LONGITUDE}, {MAX_LONGITUDE}] for node {self.id!r}"
            )

    def straight_line_distance_km(self, other: "Node") -> float:
        """Great-circle distance to another node, in kilometres.

        Named for what it is so it is never mistaken for road distance. Use it
        as an A* heuristic or a sanity check - never as an edge weight, which
        must come from the road network itself.
        """
        return haversine_distance_km(self.latitude, self.longitude, other.latitude, other.longitude)


@dataclass(frozen=True, slots=True)
class Edge:
    """A one-way road segment leaving some node.

    The source is implied by the adjacency list entry the edge lives in, so it
    is not repeated here.

    Both weights are stored rather than derived from one another: travel time is
    not distance divided by a constant speed, because a two-kilometre arterial
    road and a two-kilometre lane through a market are not the same drive, and
    a fire truck cares about the second number.

    Units: `distance` is kilometres, `travel_time` is minutes - the same units
    the `routes` table uses.
    """

    destination: NodeId
    distance: float
    travel_time: float

    def __post_init__(self) -> None:
        if not self.destination:
            raise ValueError("Edge destination must not be empty")
        if self.distance < 0:
            raise ValueError(f"Edge distance must not be negative, got {self.distance}")
        if self.travel_time < 0:
            raise ValueError(f"Edge travel time must not be negative, got {self.travel_time}")

    @property
    def average_speed_kmh(self) -> float:
        """Implied average speed over this segment, in km/h.

        Zero when the segment takes no time, which keeps this safe to call on
        the zero-length connector edges used to splice a point onto the network.
        """
        return 0.0 if self.travel_time <= 0 else self.distance / (self.travel_time / 60.0)


@dataclass
class Graph:
    """A directed road network stored as an adjacency list.

    Adjacency list rather than a matrix: road networks are sparse - an
    intersection has three or four exits, not thousands - so a matrix would be
    almost entirely empty, and a traversal only ever asks for one node's
    neighbours.

    Edges are one-way by default, because one-way streets are real. Pass
    `bidirectional=True` to `add_edge` for an ordinary two-way road.
    """

    _nodes: dict[NodeId, Node] = field(default_factory=dict, repr=False)
    _adjacency: dict[NodeId, list[Edge]] = field(default_factory=dict, repr=False)

    # ------------------------------------------------------------------ build

    def add_node(self, node: Node) -> Node:
        """Add a node.

        Raises `DuplicateNodeError` rather than overwriting: replacing a node
        silently would strand the edges already pointing at it, and a repeated
        id is far more often a bug than an intention.
        """
        if node.id in self._nodes:
            raise DuplicateNodeError(f"Node {node.id!r} is already in the graph")

        self._nodes[node.id] = node
        self._adjacency[node.id] = []
        return node

    def add_edge(
        self,
        source: NodeId,
        destination: NodeId,
        distance: float,
        travel_time: float,
        *,
        bidirectional: bool = False,
    ) -> Edge:
        """Join two existing nodes with a road segment.

        Both endpoints must already be nodes - an edge to an unknown place is a
        typo, not a road, and failing here is far cheaper than a traversal that
        silently never reaches it.

        Returns the forward edge. With `bidirectional=True` the reverse edge is
        added too, with the same weights.
        """
        self._require_node(source)
        self._require_node(destination)

        if source == destination:
            raise ValueError(f"Self-loop on node {source!r}: a road cannot lead nowhere")

        edge = Edge(destination=destination, distance=distance, travel_time=travel_time)
        self._adjacency[source].append(edge)

        if bidirectional:
            self._adjacency[destination].append(
                Edge(destination=source, distance=distance, travel_time=travel_time)
            )

        return edge

    # ------------------------------------------------------------------- read

    def get_node(self, node_id: NodeId) -> Node | None:
        """Look up a node, or None if it is not in the graph.

        Optional rather than raising, because callers use this to *ask whether*
        a place is on the network.
        """
        return self._nodes.get(node_id)

    def get_neighbors(self, node_id: NodeId) -> tuple[Edge, ...]:
        """Road segments leaving a node, in insertion order.

        Raises `UnknownNodeError` for a node that is not in the graph - unlike
        `get_node`, this is called from inside a traversal, where an unknown id
        means the search has gone wrong and an empty tuple would hide it.

        Returns a tuple so a caller cannot mutate the graph's internals by
        holding on to the result.
        """
        self._require_node(node_id)
        return tuple(self._adjacency[node_id])

    def has_node(self, node_id: NodeId) -> bool:
        return node_id in self._nodes

    def has_edge(self, source: NodeId, destination: NodeId) -> bool:
        """Whether at least one segment runs from `source` to `destination`."""
        if source not in self._adjacency:
            return False
        return any(edge.destination == destination for edge in self._adjacency[source])

    def nodes(self) -> Iterator[Node]:
        """Every node, in insertion order."""
        return iter(self._nodes.values())

    def edges(self) -> Iterator[tuple[NodeId, Edge]]:
        """Every `(source, edge)` pair, in insertion order."""
        for source, outgoing in self._adjacency.items():
            for edge in outgoing:
                yield source, edge

    def coordinates_for(self, path: tuple[NodeId, ...]) -> list[tuple[float, float]]:
        """Turn a node path into `(latitude, longitude)` pairs.

        The shape a map needs to draw a line. Lives here because the graph is
        what knows where its nodes are.
        """
        result = []
        for node_id in path:
            node = self._nodes.get(node_id)
            if node is None:
                raise UnknownNodeError(f"Node {node_id!r} is not in the graph")
            result.append((node.latitude, node.longitude))
        return result

    @property
    def node_count(self) -> int:
        return len(self._nodes)

    @property
    def edge_count(self) -> int:
        """Number of directed edges. A two-way road counts as two."""
        return sum(len(outgoing) for outgoing in self._adjacency.values())

    def _require_node(self, node_id: NodeId) -> None:
        if node_id not in self._nodes:
            raise UnknownNodeError(f"Node {node_id!r} is not in the graph")

    def __contains__(self, node_id: object) -> bool:
        return isinstance(node_id, str) and node_id in self._nodes

    def __len__(self) -> int:
        return len(self._nodes)

    def __repr__(self) -> str:
        return f"<Graph nodes={self.node_count} edges={self.edge_count}>"
