"""Road network graph: Node, Edge, Graph and RouteResult.

These are pure unit tests - no database, no HTTP client, no fixtures from
conftest. That is the point: the algorithms package stands on its own.
"""

from dataclasses import FrozenInstanceError

import pytest

from app.algorithms import (
    DuplicateNodeError,
    Edge,
    Graph,
    Node,
    RouteResult,
    UnknownNodeError,
    haversine_distance_km,
)

# Real Bengaluru coordinates, so distances are sanity-checkable against a map.
MG_ROAD = (12.9716, 77.5946)
KORAMANGALA = (12.9352, 77.6245)
VICTORIA_STATION = (12.9634, 77.5731)


@pytest.fixture
def example_graph() -> Graph:
    """The worked example:

        A -> B
        A -> C
        B -> D
        C -> D

    Two routes from A to D. A->C->D is shorter in both distance and time, which
    is what a path-finding algorithm will later have to discover - the graph
    itself must not assume it.
    """
    graph = Graph()
    graph.add_node(Node("A", 12.9716, 77.5946))
    graph.add_node(Node("B", 12.9800, 77.6000))
    graph.add_node(Node("C", 12.9650, 77.5900))
    graph.add_node(Node("D", 12.9750, 77.6100))

    graph.add_edge("A", "B", distance=2.0, travel_time=4.0)
    graph.add_edge("A", "C", distance=3.0, travel_time=5.0)
    graph.add_edge("B", "D", distance=4.0, travel_time=7.0)
    graph.add_edge("C", "D", distance=1.5, travel_time=3.0)
    return graph


class TestNode:
    def test_holds_its_coordinates(self):
        node = Node("n1", *MG_ROAD)

        assert node.id == "n1"
        assert node.latitude == pytest.approx(12.9716)
        assert node.longitude == pytest.approx(77.5946)

    def test_is_immutable(self):
        node = Node("n1", *MG_ROAD)

        # Frozen so the adjacency list can never point at a moved node.
        with pytest.raises(FrozenInstanceError):
            node.latitude = 0.0

    @pytest.mark.parametrize("latitude", [90.1, -90.1, 1000.0])
    def test_rejects_an_impossible_latitude(self, latitude):
        with pytest.raises(ValueError, match="Latitude"):
            Node("n1", latitude, 77.0)

    @pytest.mark.parametrize("longitude", [180.1, -180.1, 999.0])
    def test_rejects_an_impossible_longitude(self, longitude):
        with pytest.raises(ValueError, match="Longitude"):
            Node("n1", 12.0, longitude)

    def test_accepts_the_exact_bounds(self):
        assert Node("north", 90.0, 180.0).latitude == 90.0
        assert Node("south", -90.0, -180.0).longitude == -180.0

    def test_rejects_an_empty_id(self):
        with pytest.raises(ValueError, match="id must not be empty"):
            Node("", 12.0, 77.0)

    def test_straight_line_distance_matches_reality(self):
        mg_road = Node("mg", *MG_ROAD)
        koramangala = Node("kor", *KORAMANGALA)

        # ~5.19 km apart in a straight line, cross-checked against an
        # equirectangular approximation of the same two points.
        assert mg_road.straight_line_distance_km(koramangala) == pytest.approx(5.19, abs=0.05)

    def test_straight_line_distance_is_symmetric_and_zero_to_itself(self):
        a = Node("a", *MG_ROAD)
        b = Node("b", *VICTORIA_STATION)

        assert a.straight_line_distance_km(b) == pytest.approx(b.straight_line_distance_km(a))
        assert a.straight_line_distance_km(a) == pytest.approx(0.0)


class TestEdge:
    def test_holds_destination_distance_and_travel_time(self):
        edge = Edge(destination="B", distance=2.5, travel_time=6.0)

        assert edge.destination == "B"
        assert edge.distance == 2.5
        assert edge.travel_time == 6.0

    def test_rejects_negative_weights(self):
        with pytest.raises(ValueError, match="[Dd]istance must not be negative"):
            Edge(destination="B", distance=-1.0, travel_time=5.0)

        with pytest.raises(ValueError, match="travel time must not be negative"):
            Edge(destination="B", distance=1.0, travel_time=-5.0)

    def test_rejects_an_empty_destination(self):
        with pytest.raises(ValueError, match="destination must not be empty"):
            Edge(destination="", distance=1.0, travel_time=1.0)

    def test_zero_weights_are_allowed(self):
        # Zero-length connectors splice a place onto the nearest road.
        edge = Edge(destination="B", distance=0.0, travel_time=0.0)
        assert edge.average_speed_kmh == 0.0

    def test_average_speed_is_derived_from_both_weights(self):
        # 6 km in 12 minutes is 30 km/h.
        assert Edge("B", distance=6.0, travel_time=12.0).average_speed_kmh == pytest.approx(30.0)

    def test_travel_time_is_independent_of_distance(self):
        """Two equally long roads can take very different times."""
        arterial = Edge("B", distance=2.0, travel_time=2.0)
        congested = Edge("C", distance=2.0, travel_time=12.0)

        assert arterial.distance == congested.distance
        assert arterial.average_speed_kmh > congested.average_speed_kmh


class TestAddNode:
    def test_adds_and_returns_the_node(self):
        graph = Graph()
        node = graph.add_node(Node("A", *MG_ROAD))

        assert node.id == "A"
        assert graph.node_count == 1
        assert "A" in graph

    def test_rejects_a_duplicate_id(self):
        graph = Graph()
        graph.add_node(Node("A", *MG_ROAD))

        # Overwriting would strand the edges already pointing at it.
        with pytest.raises(DuplicateNodeError, match="already in the graph"):
            graph.add_node(Node("A", *KORAMANGALA))

    def test_a_new_node_starts_with_no_neighbors(self):
        graph = Graph()
        graph.add_node(Node("A", *MG_ROAD))

        assert graph.get_neighbors("A") == ()


class TestAddEdge:
    def test_creates_a_one_way_segment(self, example_graph):
        assert example_graph.has_edge("A", "B") is True
        # Roads are one-way unless declared otherwise.
        assert example_graph.has_edge("B", "A") is False

    def test_bidirectional_adds_the_reverse_too(self):
        graph = Graph()
        graph.add_node(Node("A", *MG_ROAD))
        graph.add_node(Node("B", *KORAMANGALA))

        graph.add_edge("A", "B", distance=2.0, travel_time=4.0, bidirectional=True)

        assert graph.has_edge("A", "B") is True
        assert graph.has_edge("B", "A") is True
        assert graph.edge_count == 2

        reverse = graph.get_neighbors("B")[0]
        assert reverse.destination == "A"
        assert reverse.distance == 2.0
        assert reverse.travel_time == 4.0

    def test_rejects_an_unknown_source_or_destination(self):
        graph = Graph()
        graph.add_node(Node("A", *MG_ROAD))

        with pytest.raises(UnknownNodeError, match="'ghost'"):
            graph.add_edge("A", "ghost", distance=1.0, travel_time=1.0)

        with pytest.raises(UnknownNodeError, match="'ghost'"):
            graph.add_edge("ghost", "A", distance=1.0, travel_time=1.0)

    def test_rejects_a_self_loop(self):
        graph = Graph()
        graph.add_node(Node("A", *MG_ROAD))

        with pytest.raises(ValueError, match="Self-loop"):
            graph.add_edge("A", "A", distance=1.0, travel_time=1.0)

    def test_rejects_negative_weights(self):
        graph = Graph()
        graph.add_node(Node("A", *MG_ROAD))
        graph.add_node(Node("B", *KORAMANGALA))

        with pytest.raises(ValueError, match="must not be negative"):
            graph.add_edge("A", "B", distance=-1.0, travel_time=1.0)

    def test_parallel_edges_are_allowed(self):
        """Two roads can join the same pair of intersections."""
        graph = Graph()
        graph.add_node(Node("A", *MG_ROAD))
        graph.add_node(Node("B", *KORAMANGALA))

        graph.add_edge("A", "B", distance=2.0, travel_time=10.0)  # short but slow
        graph.add_edge("A", "B", distance=5.0, travel_time=4.0)  # long but fast

        neighbors = graph.get_neighbors("A")
        assert len(neighbors) == 2
        assert {edge.distance for edge in neighbors} == {2.0, 5.0}


class TestGetNode:
    def test_returns_the_node(self, example_graph):
        node = example_graph.get_node("A")

        assert node is not None
        assert node.id == "A"
        assert node.latitude == pytest.approx(12.9716)

    def test_returns_none_for_an_unknown_id(self, example_graph):
        # Optional, because callers use this to ask whether a place is on the network.
        assert example_graph.get_node("nowhere") is None


class TestGetNeighbors:
    def test_returns_outgoing_edges_in_insertion_order(self, example_graph):
        neighbors = example_graph.get_neighbors("A")

        assert [edge.destination for edge in neighbors] == ["B", "C"]
        assert neighbors[0].distance == 2.0
        assert neighbors[1].distance == 3.0

    def test_returns_empty_for_a_dead_end(self, example_graph):
        # D is reachable but leads nowhere.
        assert example_graph.get_neighbors("D") == ()

    def test_raises_for_an_unknown_node(self, example_graph):
        # Unlike get_node: inside a traversal an unknown id is a bug, and an
        # empty tuple would hide it.
        with pytest.raises(UnknownNodeError, match="'nowhere'"):
            example_graph.get_neighbors("nowhere")

    def test_result_cannot_mutate_the_graph(self, example_graph):
        neighbors = example_graph.get_neighbors("A")

        assert isinstance(neighbors, tuple)
        # A tuple cannot be appended to, so the adjacency list is safe.
        assert example_graph.get_neighbors("A") == neighbors


class TestExampleNetwork:
    """The adjacency list for the worked example."""

    def test_structure_matches_the_specification(self, example_graph):
        adjacency = {
            node.id: [edge.destination for edge in example_graph.get_neighbors(node.id)]
            for node in example_graph.nodes()
        }

        assert adjacency == {"A": ["B", "C"], "B": ["D"], "C": ["D"], "D": []}

    def test_counts(self, example_graph):
        assert example_graph.node_count == 4
        assert example_graph.edge_count == 4
        assert len(example_graph) == 4

    def test_both_routes_from_a_to_d_exist(self, example_graph):
        """A->B->D and A->C->D. Neither is privileged by the structure."""
        assert example_graph.has_edge("A", "B") and example_graph.has_edge("B", "D")
        assert example_graph.has_edge("A", "C") and example_graph.has_edge("C", "D")

    def test_road_distance_differs_from_straight_line_distance(self, example_graph):
        """The graph models roads, not lines between points.

        A->C is 3 km by road, but the two nodes are well under 1 km apart in a
        straight line. Only the edge knows the real driving distance.
        """
        a = example_graph.get_node("A")
        c = example_graph.get_node("C")
        road_edge = next(e for e in example_graph.get_neighbors("A") if e.destination == "C")

        assert a.straight_line_distance_km(c) < road_edge.distance

    def test_edges_iterates_every_segment(self, example_graph):
        pairs = {(source, edge.destination) for source, edge in example_graph.edges()}

        assert pairs == {("A", "B"), ("A", "C"), ("B", "D"), ("C", "D")}

    def test_coordinates_for_a_path(self, example_graph):
        coordinates = example_graph.coordinates_for(("A", "C", "D"))

        assert len(coordinates) == 3
        assert coordinates[0] == pytest.approx((12.9716, 77.5946))

    def test_coordinates_for_rejects_an_unknown_node(self, example_graph):
        with pytest.raises(UnknownNodeError):
            example_graph.coordinates_for(("A", "nowhere"))


class TestRouteResult:
    def test_describes_a_found_route(self):
        result = RouteResult(
            path=("A", "C", "D"), distance=4.5, travel_time=8.0, algorithm_used="DIJKSTRA"
        )

        assert result.found is True
        assert result.source == "A"
        assert result.destination == "D"
        assert result.edge_count == 2
        assert result.average_speed_kmh == pytest.approx(33.75)

    def test_not_found_is_a_real_outcome_not_an_error(self):
        result = RouteResult.not_found("DIJKSTRA", nodes_explored=12)

        # A closed bridge or one-way system can genuinely strand a station.
        assert result.found is False
        assert result.path == ()
        assert result.source is None
        assert result.edge_count == 0
        assert result.nodes_explored == 12

    def test_rejects_negative_costs(self):
        with pytest.raises(ValueError, match="[Dd]istance must not be negative"):
            RouteResult(path=("A",), distance=-1.0, travel_time=0.0, algorithm_used="X")

    def test_rejects_a_cost_on_an_empty_path(self):
        with pytest.raises(ValueError, match="empty path cannot have a non-zero cost"):
            RouteResult(path=(), distance=5.0, travel_time=1.0, algorithm_used="X")

    def test_rejects_a_missing_algorithm_name(self):
        with pytest.raises(ValueError, match="Algorithm name"):
            RouteResult(path=("A",), distance=0.0, travel_time=0.0, algorithm_used="")

    def test_is_immutable(self):
        result = RouteResult(path=("A",), distance=0.0, travel_time=0.0, algorithm_used="X")

        with pytest.raises(FrozenInstanceError):
            result.distance = 99.0

    def test_coordinates_come_from_the_graph(self, example_graph):
        result = RouteResult(
            path=("A", "C", "D"), distance=4.5, travel_time=8.0, algorithm_used="DIJKSTRA"
        )

        coordinates = result.coordinates(example_graph)

        assert len(coordinates) == 3
        assert coordinates[-1] == pytest.approx((12.9750, 77.6100))


class TestHaversine:
    def test_zero_distance_between_identical_points(self):
        assert haversine_distance_km(12.9716, 77.5946, 12.9716, 77.5946) == pytest.approx(0.0)

    def test_known_distance(self):
        # MG Road to Koramangala, ~5.19 km.
        assert haversine_distance_km(*MG_ROAD, *KORAMANGALA) == pytest.approx(5.19, abs=0.05)

    def test_matches_a_published_long_distance(self):
        """London to Paris, ~343 km.

        A second anchor at a completely different scale: a formula that is
        subtly wrong tends to agree at one distance and drift at another.
        """
        london = (51.5074, -0.1278)
        paris = (48.8566, 2.3522)

        assert haversine_distance_km(*london, *paris) == pytest.approx(343.5, abs=1.0)

    def test_is_symmetric(self):
        forward = haversine_distance_km(*MG_ROAD, *VICTORIA_STATION)
        backward = haversine_distance_km(*VICTORIA_STATION, *MG_ROAD)

        assert forward == pytest.approx(backward)

    def test_handles_antipodes(self):
        # Half the Earth's circumference, ~20015 km.
        assert haversine_distance_km(0.0, 0.0, 0.0, 180.0) == pytest.approx(20015, abs=5)


class TestPackageIndependence:
    """The algorithms package must not depend on the web or database stack.

    Asserted in a test rather than only documented, so the boundary cannot erode
    by someone adding a convenient import.
    """

    def test_importing_algorithms_pulls_in_no_framework(self):
        import subprocess
        import sys

        # A clean interpreter, so nothing another test imported can mask a real
        # dependency.
        source = (
            "import sys; import app.algorithms; "
            "leaked = [m for m in ('fastapi', 'sqlalchemy', 'pydantic', 'starlette', 'httpx') "
            "if m in sys.modules]; "
            "print(','.join(leaked))"
        )
        completed = subprocess.run(
            [sys.executable, "-c", source], capture_output=True, text=True, check=True
        )

        assert (
            completed.stdout.strip() == ""
        ), f"app.algorithms leaked framework imports: {completed.stdout.strip()}"
