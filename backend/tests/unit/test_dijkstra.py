"""Dijkstra's shortest-path search over the road network.

Pure unit tests - no database, no HTTP, no fixtures from conftest.
"""

import pytest

from app.algorithms import EdgeWeight, Graph, Node, UnknownNodeError, dijkstra

# Both searches define ALGORITHM_NAME and complexity, so they are imported from
# their own module rather than the package, where the names would collide.
from app.algorithms.dijkstra import ALGORITHM_NAME, complexity

# Coordinates are real but irrelevant to the search: the algorithm must use the
# edge weights, never the distance between these points.
COORDS = {
    "A": (12.9716, 77.5946),
    "B": (12.9800, 77.6000),
    "C": (12.9650, 77.5900),
    "D": (12.9750, 77.6100),
    "E": (12.9900, 77.6200),
}


def build(nodes: list[str], edges: list[tuple]) -> Graph:
    """Build a graph from node ids and `(source, dest, distance, time)` tuples."""
    graph = Graph()
    for node_id in nodes:
        latitude, longitude = COORDS.get(node_id, (12.9, 77.6))
        graph.add_node(Node(node_id, latitude, longitude))
    for source, destination, distance, travel_time in edges:
        graph.add_edge(source, destination, distance=distance, travel_time=travel_time)
    return graph


@pytest.fixture
def example_graph() -> Graph:
    """The worked example.

        A -> B (2.0 km, 4 min)     B -> D (4.0 km, 7 min)
        A -> C (3.0 km, 5 min)     C -> D (1.5 km, 3 min)

    A->B->D is 6.0 km / 11 min; A->C->D is 4.5 km / 8 min.
    """
    return build(
        ["A", "B", "C", "D"],
        [("A", "B", 2.0, 4.0), ("A", "C", 3.0, 5.0), ("B", "D", 4.0, 7.0), ("C", "D", 1.5, 3.0)],
    )


class TestShortestRoute:
    def test_finds_the_expected_path(self, example_graph):
        result = dijkstra(example_graph, "A", "D")

        assert result.found is True
        assert result.path == ("A", "C", "D")

    def test_returns_distance_travel_time_and_algorithm(self, example_graph):
        result = dijkstra(example_graph, "A", "D")

        assert result.distance == pytest.approx(4.5)  # 3.0 + 1.5
        assert result.travel_time == pytest.approx(8.0)  # 5.0 + 3.0
        assert result.algorithm_used == "DIJKSTRA"

    def test_does_not_take_the_route_with_fewer_hops_when_it_costs_more(self, example_graph):
        """Both candidate routes have two edges, so hop count cannot decide it."""
        result = dijkstra(example_graph, "A", "D")

        assert result.edge_count == 2
        assert "B" not in result.path

    def test_totals_match_the_edges_actually_traversed(self, example_graph):
        result = dijkstra(example_graph, "A", "D")

        # Re-walk the returned path against the graph and sum independently.
        distance = 0.0
        travel_time = 0.0
        for current, following in zip(result.path, result.path[1:], strict=False):
            edge = next(
                e for e in example_graph.get_neighbors(current) if e.destination == following
            )
            distance += edge.distance
            travel_time += edge.travel_time

        assert distance == pytest.approx(result.distance)
        assert travel_time == pytest.approx(result.travel_time)

    def test_single_edge_route(self, example_graph):
        result = dijkstra(example_graph, "A", "B")

        assert result.path == ("A", "B")
        assert result.distance == pytest.approx(2.0)
        assert result.travel_time == pytest.approx(4.0)

    def test_uses_road_weights_not_the_distance_between_coordinates(self):
        """The decisive test for "not a straight line between GPS points".

        The direct road A->D is a long detour; going via B is far shorter by
        road even though A and D are near each other on a map. A search that
        measured coordinates would take the direct edge.
        """
        graph = build(
            ["A", "B", "D"],
            [
                ("A", "D", 40.0, 60.0),  # direct road, but a huge detour
                ("A", "B", 1.0, 2.0),
                ("B", "D", 1.0, 2.0),
            ],
        )

        straight_line = graph.get_node("A").straight_line_distance_km(graph.get_node("D"))
        result = dijkstra(graph, "A", "D")

        assert result.path == ("A", "B", "D")
        assert result.distance == pytest.approx(2.0)
        # The road route is far longer than the crow-flies distance, and the
        # result reports the road figure.
        assert result.distance > straight_line


class TestUnreachableDestination:
    def test_returns_not_found_when_no_path_exists(self):
        # E is on the network but nothing leads to it.
        graph = build(["A", "B", "E"], [("A", "B", 1.0, 1.0)])

        result = dijkstra(graph, "A", "E")

        assert result.found is False
        assert result.path == ()
        assert result.distance == 0.0
        assert result.travel_time == 0.0
        assert result.algorithm_used == "DIJKSTRA"

    def test_a_one_way_road_is_not_traversed_backwards(self):
        graph = build(["A", "B"], [("A", "B", 1.0, 1.0)])

        assert dijkstra(graph, "A", "B").found is True
        # One-way: there is no B -> A edge.
        assert dijkstra(graph, "B", "A").found is False

    def test_reports_how_much_was_explored_before_giving_up(self):
        graph = build(["A", "B", "C", "E"], [("A", "B", 1.0, 1.0), ("B", "C", 1.0, 1.0)])

        result = dijkstra(graph, "A", "E")

        assert result.found is False
        # A, B and C were all settled before the search ran out of frontier.
        assert result.nodes_explored == 3

    def test_unknown_endpoint_raises_rather_than_reporting_not_found(self, example_graph):
        # A typo is not the same as "no route exists", and must not look like one.
        with pytest.raises(UnknownNodeError, match="'nowhere'"):
            dijkstra(example_graph, "A", "nowhere")

        with pytest.raises(UnknownNodeError, match="'nowhere'"):
            dijkstra(example_graph, "nowhere", "D")


class TestSourceEqualsDestination:
    def test_returns_a_zero_cost_single_node_route(self, example_graph):
        result = dijkstra(example_graph, "A", "A")

        assert result.found is True
        assert result.path == ("A",)
        assert result.distance == 0.0
        assert result.travel_time == 0.0
        assert result.edge_count == 0
        assert result.algorithm_used == "DIJKSTRA"

    def test_works_for_an_isolated_node(self):
        graph = build(["A"], [])

        result = dijkstra(graph, "A", "A")

        assert result.found is True
        assert result.path == ("A",)

    def test_unknown_node_still_raises(self):
        graph = build(["A"], [])

        with pytest.raises(UnknownNodeError):
            dijkstra(graph, "ghost", "ghost")


class TestMultipleRoutes:
    def test_picks_the_cheapest_of_several_paths(self):
        graph = build(
            ["A", "B", "C", "D", "E"],
            [
                ("A", "B", 1.0, 1.0),
                ("B", "D", 1.0, 1.0),  # 2.0 via B
                ("A", "C", 0.5, 0.5),
                ("C", "D", 0.5, 0.5),  # 1.0 via C  <- cheapest
                ("A", "E", 3.0, 3.0),
                ("E", "D", 3.0, 3.0),  # 6.0 via E
            ],
        )

        result = dijkstra(graph, "A", "D")

        assert result.path == ("A", "C", "D")
        assert result.distance == pytest.approx(1.0)

    def test_prefers_more_hops_when_they_are_cheaper(self):
        """Dijkstra minimises cost, not hop count."""
        graph = build(
            ["A", "B", "C", "D"],
            [
                ("A", "D", 10.0, 10.0),  # 1 hop, expensive
                ("A", "B", 1.0, 1.0),
                ("B", "C", 1.0, 1.0),
                ("C", "D", 1.0, 1.0),  # 3 hops, cheap
            ],
        )

        result = dijkstra(graph, "A", "D")

        assert result.path == ("A", "B", "C", "D")
        assert result.distance == pytest.approx(3.0)

    def test_shortest_and_fastest_can_be_different_routes(self):
        """The reason both weights exist.

        Via B is shorter in kilometres; via C is quicker in minutes - a longer
        road on a clear arterial. A fire truck usually wants the second.
        """
        graph = build(
            ["A", "B", "C", "D"],
            [
                ("A", "B", 2.0, 20.0),
                ("B", "D", 2.0, 20.0),  # 4 km, 40 min
                ("A", "C", 6.0, 5.0),
                ("C", "D", 6.0, 5.0),  # 12 km, 10 min
            ],
        )

        shortest = dijkstra(graph, "A", "D", weight=EdgeWeight.DISTANCE)
        fastest = dijkstra(graph, "A", "D", weight=EdgeWeight.TRAVEL_TIME)

        assert shortest.path == ("A", "B", "D")
        assert shortest.distance == pytest.approx(4.0)
        assert shortest.travel_time == pytest.approx(40.0)

        assert fastest.path == ("A", "C", "D")
        assert fastest.distance == pytest.approx(12.0)
        assert fastest.travel_time == pytest.approx(10.0)

        # Whichever is optimised, both totals describe the one route taken.
        assert shortest.travel_time > fastest.travel_time
        assert shortest.distance < fastest.distance

    def test_parallel_edges_the_cheaper_one_is_used(self):
        graph = Graph()
        graph.add_node(Node("A", *COORDS["A"]))
        graph.add_node(Node("D", *COORDS["D"]))
        graph.add_edge("A", "D", distance=9.0, travel_time=9.0)
        graph.add_edge("A", "D", distance=2.0, travel_time=2.0)  # the better road

        result = dijkstra(graph, "A", "D")

        assert result.path == ("A", "D")
        # Reconstruction must report the edge actually chosen, not the first one.
        assert result.distance == pytest.approx(2.0)
        assert result.travel_time == pytest.approx(2.0)

    def test_equal_cost_routes_both_remain_valid(self):
        graph = build(
            ["A", "B", "C", "D"],
            [
                ("A", "B", 1.0, 1.0),
                ("B", "D", 1.0, 1.0),
                ("A", "C", 1.0, 1.0),
                ("C", "D", 1.0, 1.0),
            ],
        )

        result = dijkstra(graph, "A", "D")

        # Either is correct; the cost is what must be right.
        assert result.path in {("A", "B", "D"), ("A", "C", "D")}
        assert result.distance == pytest.approx(2.0)

    def test_a_cheaper_path_found_later_replaces_the_earlier_one(self):
        """Exercises relaxation: D is first reached expensively via B, then
        improved via C, and the parent map must follow the improvement.
        """
        graph = build(
            ["A", "B", "C", "D"],
            [
                ("A", "B", 1.0, 1.0),
                ("B", "D", 100.0, 100.0),
                ("A", "C", 2.0, 2.0),
                ("C", "D", 1.0, 1.0),
            ],
        )

        result = dijkstra(graph, "A", "D")

        assert result.path == ("A", "C", "D")
        assert result.distance == pytest.approx(3.0)


class TestEmptyGraph:
    def test_search_on_an_empty_graph_raises_unknown_node(self):
        graph = Graph()

        assert graph.node_count == 0
        # There is no "A" to route from, so this is bad input, not "no route".
        with pytest.raises(UnknownNodeError, match="'A'"):
            dijkstra(graph, "A", "B")

    def test_graph_with_nodes_but_no_edges(self):
        graph = build(["A", "B"], [])

        result = dijkstra(graph, "A", "B")

        assert result.found is False
        assert result.nodes_explored == 1  # only the source could be settled


class TestSearchProperties:
    def test_stops_early_once_the_destination_is_settled(self):
        """A long dead-end branch must not be explored after the answer is known."""
        graph = build(
            ["A", "B", "C", "D", "E"],
            [
                ("A", "B", 1.0, 1.0),  # destination, cheap
                ("A", "C", 50.0, 50.0),
                ("C", "D", 1.0, 1.0),
                ("D", "E", 1.0, 1.0),
            ],
        )

        result = dijkstra(graph, "A", "B")

        assert result.path == ("A", "B")
        # Only A and B are settled; the expensive branch is never expanded.
        assert result.nodes_explored == 2

    def test_algorithm_name_matches_the_domain_enum(self):
        """The algorithms package cannot import the ORM enums, so the two names
        are pinned together here instead of drifting apart silently.
        """
        from app.models.enums import AlgorithmType

        assert AlgorithmType.DIJKSTRA.value == ALGORITHM_NAME

    def test_complexity_is_documented(self):
        assert complexity() == "O((V + E) log V)"
        assert "log" in dijkstra.__doc__

    def test_result_coordinates_can_be_drawn(self, example_graph):
        result = dijkstra(example_graph, "A", "D")

        coordinates = result.coordinates(example_graph)

        assert len(coordinates) == len(result.path)
        assert coordinates[0] == pytest.approx(COORDS["A"])
        assert coordinates[-1] == pytest.approx(COORDS["D"])

    def test_scales_to_a_larger_network(self):
        """A 40x40 grid: 1600 nodes, ~3120 directed edges.

        The cheapest route from one corner to the other costs 78 units whichever
        way it turns, which pins the cost without pinning an arbitrary path.
        """
        size = 40
        graph = Graph()
        for row in range(size):
            for column in range(size):
                graph.add_node(Node(f"{row}:{column}", 12.9 + row / 1000, 77.6 + column / 1000))

        for row in range(size):
            for column in range(size):
                if column + 1 < size:
                    graph.add_edge(
                        f"{row}:{column}", f"{row}:{column + 1}", distance=1.0, travel_time=1.0
                    )
                if row + 1 < size:
                    graph.add_edge(
                        f"{row}:{column}", f"{row + 1}:{column}", distance=1.0, travel_time=1.0
                    )

        result = dijkstra(graph, "0:0", f"{size - 1}:{size - 1}")

        assert result.found is True
        assert result.distance == pytest.approx(2 * (size - 1))
        assert result.edge_count == 2 * (size - 1)
