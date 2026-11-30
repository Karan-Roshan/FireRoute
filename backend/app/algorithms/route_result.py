"""The value a path-finding algorithm returns.

Kept separate from any particular algorithm so Dijkstra, A* and the straight-line
baseline all hand back the same shape, and callers never branch on which one ran.
"""

from dataclasses import dataclass

from app.algorithms.graph import Edge, Graph, NodeId


@dataclass(frozen=True, slots=True)
class RouteResult:
    """A path through the road network, with its cost.

    Units: `distance` is kilometres and `travel_time` is minutes. The names
    match `Edge` and the `routes` table columns, so a value keeps its meaning
    from the road segment, through the search, to the persisted row.

    A search that finds nothing returns `RouteResult.not_found(...)` rather than
    None, so a caller can report *which* algorithm failed and how much of the
    graph it explored without a null check first.
    """

    path: tuple[NodeId, ...]
    distance: float
    travel_time: float
    algorithm_used: str
    nodes_explored: int = 0

    def __post_init__(self) -> None:
        if self.distance < 0:
            raise ValueError(f"Distance must not be negative, got {self.distance}")
        if self.travel_time < 0:
            raise ValueError(f"Travel time must not be negative, got {self.travel_time}")
        if self.nodes_explored < 0:
            raise ValueError(f"Nodes explored must not be negative, got {self.nodes_explored}")
        if not self.algorithm_used:
            raise ValueError("Algorithm name must not be empty")
        if not self.path and (self.distance or self.travel_time):
            raise ValueError("An empty path cannot have a non-zero cost")

    @classmethod
    def not_found(cls, algorithm: str, nodes_explored: int = 0) -> "RouteResult":
        """No route exists between the endpoints.

        A real outcome on a road network - a closed bridge or a one-way system
        can genuinely leave a station unreachable - not an error.
        """
        return cls(
            path=(),
            distance=0.0,
            travel_time=0.0,
            algorithm_used=algorithm,
            nodes_explored=nodes_explored,
        )

    @property
    def found(self) -> bool:
        """Whether a route was found."""
        return bool(self.path)

    @property
    def source(self) -> NodeId | None:
        return self.path[0] if self.path else None

    @property
    def destination(self) -> NodeId | None:
        return self.path[-1] if self.path else None

    @property
    def edge_count(self) -> int:
        """Road segments traversed. One fewer than the number of nodes."""
        return max(len(self.path) - 1, 0)

    @property
    def average_speed_kmh(self) -> float:
        """Average speed over the whole route, in km/h. Zero if it took no time."""
        return 0.0 if self.travel_time <= 0 else self.distance / (self.travel_time / 60.0)

    def coordinates(self, graph: Graph) -> list[tuple[float, float]]:
        """The route as `(latitude, longitude)` pairs, ready to draw on a map.

        The graph is passed in rather than held, so a result stays a plain value
        that can be cached or serialised without dragging the network with it.
        """
        return graph.coordinates_for(self.path)

    def __repr__(self) -> str:
        if not self.found:
            return f"<RouteResult not found algorithm_used={self.algorithm_used}>"
        return (
            f"<RouteResult {' -> '.join(self.path)} "
            f"{self.distance:.2f}km {self.travel_time:.1f}min "
            f"algorithm_used={self.algorithm_used}>"
        )


def reconstruct_path(
    parents: dict[NodeId, tuple[NodeId, Edge]],
    source: NodeId,
    destination: NodeId,
) -> tuple[tuple[NodeId, ...], float, float]:
    """Walk a parent map backwards into a path and its two totals.

    Shared by every search, so Dijkstra and A* report costs identically.

    Both totals are summed from the edges actually traversed, so the reported
    distance and travel time always describe the same physical route - even when
    the search minimised only one of them. The parent map stores the edge, not
    just the predecessor, because with parallel edges only the edge knows which
    road was taken.
    """
    nodes: list[NodeId] = [destination]
    distance = 0.0
    travel_time = 0.0

    current = destination
    while current != source:
        predecessor, edge = parents[current]
        distance += edge.distance
        travel_time += edge.travel_time
        nodes.append(predecessor)
        current = predecessor

    nodes.reverse()
    return tuple(nodes), distance, travel_time
