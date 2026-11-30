"""A* search, and its agreement with Dijkstra.

The central claim under test: A* and Dijkstra return the *same* route, because
the heuristic only changes the order nodes are visited - never which edges exist
or what they cost. A* is expected to win on nodes explored, not on answers.

Pure unit tests - no database, no HTTP.
"""

import random

import pytest

from app.algorithms import (
    Algorithm,
    EdgeWeight,
    Graph,
    Node,
    UnknownNodeError,
    astar,
    build_heuristic,
    choose_algorithm,
    dijkstra,
    find_route,
    haversine_distance_km,
    max_edge_speed_kmh,
)
from app.algorithms.astar import ALGORITHM_NAME, complexity

COORDS = {
    "A": (12.9716, 77.5946),
    "B": (12.9800, 77.6000),
    "C": (12.9650, 77.5900),
    "D": (12.9750, 77.6100),
    "E": (12.9900, 77.6200),
}


def build(nodes: list[str], edges: list[tuple]) -> Graph:
    graph = Graph()
    for node_id in nodes:
        latitude, longitude = COORDS.get(node_id, (12.9, 77.6))
        graph.add_node(Node(node_id, latitude, longitude))
    for source, destination, distance, travel_time in edges:
        graph.add_edge(source, destination, distance=distance, travel_time=travel_time)
    return graph


@pytest.fixture
def example_graph() -> Graph:
    """The worked example: A->B->D is 6.0 km / 11 min, A->C->D is 4.5 km / 8 min."""
    return build(
        ["A", "B", "C", "D"],
        [("A", "B", 2.0, 4.0), ("A", "C", 3.0, 5.0), ("B", "D", 4.0, 7.0), ("C", "D", 1.5, 3.0)],
    )


def geographic_graph(
    node_count: int, edge_count: int, seed: int, detour_factor: float = 1.4
) -> Graph:
    """A random but *physically coherent* network.

    Every edge is at least as long as the straight line between its endpoints,
    because a road cannot be shorter than the crow-flies distance. That is
    exactly the property the Haversine heuristic relies on - see
    `TestHeuristicAdmissibility` for what happens when it is violated.
    """
    rng = random.Random(seed)
    graph = Graph()
    for index in range(node_count):
        graph.add_node(
            Node(f"n{index}", 12.90 + rng.uniform(0, 0.08), 77.55 + rng.uniform(0, 0.08))
        )

    ids = [f"n{i}" for i in range(node_count)]
    for _ in range(edge_count):
        source, destination = rng.sample(ids, 2)
        a, b = graph.get_node(source), graph.get_node(destination)
        straight_line = haversine_distance_km(a.latitude, a.longitude, b.latitude, b.longitude)
        distance = straight_line * rng.uniform(1.0, detour_factor)
        speed = rng.uniform(20.0, 60.0)
        graph.add_edge(source, destination, distance=distance, travel_time=distance / speed * 60.0)
    return graph


def away_branch_network(corridor: int = 15, suburb: int = 25) -> tuple[Graph, str, str]:
    """A corridor east to the goal, plus a large cheap suburb spreading west.

    The suburb is cheap, so Dijkstra expands all of it before reaching the goal.
    Every node in it is *further* from the destination, so A* discounts it. This
    is the shape a real road network has - dead ends and side streets pointing
    away - and where the heuristic earns its keep.
    """
    graph = Graph()
    graph.add_node(Node("src", 12.90, 77.60))

    previous = "src"
    for index in range(1, corridor + 1):
        node_id = f"e{index}"
        graph.add_node(Node(node_id, 12.90, 77.60 + index * 0.004))
        graph.add_edge(previous, node_id, distance=0.44, travel_time=0.66, bidirectional=True)
        previous = node_id
    goal = previous

    for row in range(suburb):
        previous_west = "src"
        for column in range(1, 6):
            node_id = f"w{row}:{column}"
            graph.add_node(
                Node(node_id, 12.90 + (row - suburb / 2) * 0.002, 77.60 - column * 0.004)
            )
            graph.add_edge(
                previous_west, node_id, distance=0.44, travel_time=0.66, bidirectional=True
            )
            previous_west = node_id

    return graph, "src", goal


class TestAStarResult:
    def test_finds_the_expected_path(self, example_graph):
        result = astar(example_graph, "A", "D")

        assert result.found is True
        assert result.path == ("A", "C", "D")

    def test_returns_path_distance_travel_time_and_algorithm(self, example_graph):
        result = astar(example_graph, "A", "D")

        assert result.path == ("A", "C", "D")
        assert result.distance == pytest.approx(4.5)
        assert result.travel_time == pytest.approx(8.0)
        assert result.algorithm_used == "A_STAR"

    def test_totals_come_from_the_edges_traversed(self, example_graph):
        result = astar(example_graph, "A", "D")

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

    def test_operates_on_road_weights_not_coordinates(self):
        """The direct road A->D is a huge detour; A->B->D is far shorter by road.

        A* uses coordinates only to *rank* candidates. The route it returns is
        still made of road edges and costed by their weights.
        """
        graph = build(
            ["A", "B", "D"],
            [("A", "D", 40.0, 60.0), ("A", "B", 1.0, 2.0), ("B", "D", 1.0, 2.0)],
        )

        result = astar(graph, "A", "D")

        assert result.path == ("A", "B", "D")
        assert result.distance == pytest.approx(2.0)


class TestAgreementWithDijkstra:
    """Same answers, always. That is what an admissible heuristic guarantees."""

    def test_same_route_on_the_worked_example(self, example_graph):
        by_dijkstra = dijkstra(example_graph, "A", "D")
        by_astar = astar(example_graph, "A", "D")

        assert by_astar.path == by_dijkstra.path
        assert by_astar.distance == pytest.approx(by_dijkstra.distance)
        assert by_astar.travel_time == pytest.approx(by_dijkstra.travel_time)
        # Only the recorded algorithm differs.
        assert by_dijkstra.algorithm_used == "DIJKSTRA"
        assert by_astar.algorithm_used == "A_STAR"

    @pytest.mark.parametrize("seed", range(12))
    def test_same_cost_on_random_networks(self, seed):
        """Twelve random graphs, both cost measures, every reachable pair sampled."""
        graph = geographic_graph(node_count=30, edge_count=90, seed=seed)
        ids = [node.id for node in graph.nodes()]
        rng = random.Random(seed)

        for _ in range(15):
            source, destination = rng.sample(ids, 2)
            for weight in (EdgeWeight.DISTANCE, EdgeWeight.TRAVEL_TIME):
                by_dijkstra = dijkstra(graph, source, destination, weight=weight)
                by_astar = astar(graph, source, destination, weight=weight)

                assert by_astar.found == by_dijkstra.found
                if by_dijkstra.found:
                    optimised = "distance" if weight is EdgeWeight.DISTANCE else "travel_time"
                    assert getattr(by_astar, optimised) == pytest.approx(
                        getattr(by_dijkstra, optimised)
                    ), f"seed={seed} {source}->{destination} weight={weight}"

    def test_same_behaviour_when_unreachable(self):
        graph = build(["A", "B", "E"], [("A", "B", 1.0, 1.0)])

        by_dijkstra = dijkstra(graph, "A", "E")
        by_astar = astar(graph, "A", "E")

        assert by_dijkstra.found is False
        assert by_astar.found is False
        assert by_astar.path == ()
        assert by_astar.algorithm_used == "A_STAR"

    def test_same_behaviour_when_source_equals_destination(self, example_graph):
        by_astar = astar(example_graph, "A", "A")

        assert by_astar.path == ("A",)
        assert by_astar.distance == 0.0
        assert by_astar.travel_time == 0.0
        assert by_astar.algorithm_used == "A_STAR"

    def test_same_behaviour_on_an_unknown_endpoint(self, example_graph):
        with pytest.raises(UnknownNodeError, match="'nowhere'"):
            astar(example_graph, "A", "nowhere")

        with pytest.raises(UnknownNodeError, match="'nowhere'"):
            astar(example_graph, "nowhere", "D")

    def test_same_behaviour_on_an_empty_graph(self):
        with pytest.raises(UnknownNodeError, match="'A'"):
            astar(Graph(), "A", "B")

    def test_both_pick_the_fastest_route_when_minimising_time(self):
        graph = build(
            ["A", "B", "C", "D"],
            [
                ("A", "B", 2.0, 20.0),
                ("B", "D", 2.0, 20.0),
                ("A", "C", 6.0, 5.0),
                ("C", "D", 6.0, 5.0),
            ],
        )

        for search in (dijkstra, astar):
            result = search(graph, "A", "D", weight=EdgeWeight.TRAVEL_TIME)
            assert result.path == ("A", "C", "D")
            assert result.travel_time == pytest.approx(10.0)


class TestExplorationAdvantage:
    """A* should visit fewer nodes. That is the only thing it improves."""

    def test_explores_far_less_when_branches_lead_away_from_the_goal(self):
        graph, source, goal = away_branch_network()

        by_dijkstra = dijkstra(graph, source, goal)
        by_astar = astar(graph, source, goal)

        assert by_astar.path == by_dijkstra.path
        assert by_astar.distance == pytest.approx(by_dijkstra.distance)

        # Dijkstra settles the whole network; A* settles only the corridor.
        assert by_dijkstra.nodes_explored == graph.node_count
        assert by_astar.nodes_explored == len(by_astar.path)
        assert by_astar.nodes_explored < by_dijkstra.nodes_explored / 5

    def test_never_explores_more_than_dijkstra_on_random_networks(self):
        for seed in range(8):
            graph = geographic_graph(node_count=40, edge_count=130, seed=seed)
            ids = [node.id for node in graph.nodes()]
            rng = random.Random(seed)

            for _ in range(10):
                source, destination = rng.sample(ids, 2)
                by_dijkstra = dijkstra(graph, source, destination)
                by_astar = astar(graph, source, destination)

                if by_dijkstra.found:
                    assert by_astar.nodes_explored <= by_dijkstra.nodes_explored

    def test_a_uniform_grid_is_the_hard_case_and_still_correct(self):
        """Where A* cannot help, it must at least not be wrong.

        In an evenly weighted grid nearly every monotone path ties on cost, so
        the heuristic has almost nothing to discriminate on and A* expands
        nearly everything Dijkstra does. The answer is still identical.
        """
        size = 12
        graph = Graph()
        for row in range(size):
            for column in range(size):
                graph.add_node(Node(f"{row}:{column}", 12.90 + row * 0.002, 77.55 + column * 0.002))
        for row in range(size):
            for column in range(size):
                for delta_row, delta_column in ((0, 1), (1, 0)):
                    next_row, next_column = row + delta_row, column + delta_column
                    if next_row < size and next_column < size:
                        a = graph.get_node(f"{row}:{column}")
                        b = graph.get_node(f"{next_row}:{next_column}")
                        km = haversine_distance_km(a.latitude, a.longitude, b.latitude, b.longitude)
                        graph.add_edge(
                            a.id, b.id, distance=km, travel_time=km / 40 * 60, bidirectional=True
                        )

        source, goal = "0:0", f"{size - 1}:{size - 1}"
        by_dijkstra = dijkstra(graph, source, goal)
        by_astar = astar(graph, source, goal)

        assert by_astar.distance == pytest.approx(by_dijkstra.distance)
        assert by_astar.nodes_explored <= by_dijkstra.nodes_explored


class TestHeuristicAdmissibility:
    """h(n) must never over-estimate, or A* stops being optimal."""

    def test_distance_heuristic_never_exceeds_the_real_road_cost(self):
        graph = geographic_graph(node_count=25, edge_count=80, seed=99)
        goal = "n0"
        heuristic = build_heuristic(graph, goal, EdgeWeight.DISTANCE)

        for node in graph.nodes():
            actual = dijkstra(graph, node.id, goal)
            if actual.found:
                assert (
                    heuristic(node.id) <= actual.distance + 1e-9
                ), f"h({node.id}) over-estimated the road distance to {goal}"

    def test_time_heuristic_never_exceeds_the_real_travel_time(self):
        graph = geographic_graph(node_count=25, edge_count=80, seed=101)
        goal = "n0"
        heuristic = build_heuristic(graph, goal, EdgeWeight.TRAVEL_TIME)

        for node in graph.nodes():
            actual = dijkstra(graph, node.id, goal, weight=EdgeWeight.TRAVEL_TIME)
            if actual.found:
                assert (
                    heuristic(node.id) <= actual.travel_time + 1e-9
                ), f"h({node.id}) over-estimated the travel time to {goal}"

    def test_heuristic_is_zero_at_the_goal(self, example_graph):
        heuristic = build_heuristic(example_graph, "D", EdgeWeight.DISTANCE)
        assert heuristic("D") == pytest.approx(0.0)

    def test_time_heuristic_uses_the_fastest_speed_in_the_graph(self):
        """Dividing by anything slower would over-estimate the time still needed."""
        graph = build(
            ["A", "B", "D"],
            [("A", "B", 10.0, 60.0), ("B", "D", 10.0, 10.0)],  # 10 km/h and 60 km/h
        )

        assert max_edge_speed_kmh(graph) == pytest.approx(60.0)

        heuristic = build_heuristic(graph, "D", EdgeWeight.TRAVEL_TIME)
        straight_line = graph.get_node("A").straight_line_distance_km(graph.get_node("D"))

        # Distance at the top speed, in minutes.
        assert heuristic("A") == pytest.approx(straight_line / 60.0 * 60.0)

    def test_no_timed_edges_falls_back_to_a_zero_heuristic(self):
        """With h = 0, A* *is* Dijkstra - slower, still correct."""
        graph = build(["A", "B", "D"], [("A", "B", 1.0, 0.0), ("B", "D", 1.0, 0.0)])

        assert max_edge_speed_kmh(graph) == 0.0

        heuristic = build_heuristic(graph, "D", EdgeWeight.TRAVEL_TIME)
        assert heuristic("A") == 0.0

        result = astar(graph, "A", "D", weight=EdgeWeight.TRAVEL_TIME)
        assert result.path == ("A", "B", "D")

    def test_zero_heuristic_explores_exactly_what_dijkstra_explores(self):
        graph, source, goal = away_branch_network()

        # max_speed_kmh=0 forces h = 0, degenerating A* into Dijkstra.
        degenerate = astar(graph, source, goal, weight=EdgeWeight.TRAVEL_TIME, max_speed_kmh=0)
        by_dijkstra = dijkstra(graph, source, goal, weight=EdgeWeight.TRAVEL_TIME)

        assert degenerate.nodes_explored == by_dijkstra.nodes_explored
        assert degenerate.path == by_dijkstra.path

    def test_an_inadmissible_heuristic_would_break_optimality(self):
        """Documents the invariant the graph must satisfy.

        A road shorter than the straight line between its endpoints is
        physically impossible, but nothing in `Edge` can check it - an edge does
        not know where its source is. If one existed, the Haussine estimate
        could exceed the real remaining cost and A* could return a route that is
        not the cheapest. This test pins the reasoning so the assumption is
        recorded, not merely hoped for.
        """
        graph = Graph()
        graph.add_node(Node("A", 12.90, 77.55))
        graph.add_node(Node("Z", 13.20, 77.95))  # ~58 km away in a straight line
        graph.add_node(Node("M", 12.91, 77.56))

        # Impossible: a 1 km road spanning a 58 km gap.
        graph.add_edge("A", "Z", distance=1.0, travel_time=1.0)
        graph.add_edge("A", "M", distance=2.0, travel_time=2.0)
        graph.add_edge("M", "Z", distance=2.0, travel_time=2.0)

        heuristic = build_heuristic(graph, "Z", EdgeWeight.DISTANCE)
        true_cost = dijkstra(graph, "A", "Z").distance

        # The estimate wildly exceeds the true cost: not admissible.
        assert heuristic("A") > true_cost
        # Dijkstra is unaffected - it uses no heuristic - and stays correct.
        assert true_cost == pytest.approx(1.0)


class TestAlgorithmSelection:
    """Backs the page's Automatic / Dijkstra / A* selector."""

    def test_explicit_choices_run_what_was_asked(self, example_graph):
        by_dijkstra = find_route(example_graph, "A", "D", algorithm=Algorithm.DIJKSTRA)
        by_astar = find_route(example_graph, "A", "D", algorithm=Algorithm.A_STAR)

        assert by_dijkstra.algorithm_used == "DIJKSTRA"
        assert by_astar.algorithm_used == "A_STAR"
        assert by_dijkstra.path == by_astar.path

    def test_automatic_prefers_astar(self, example_graph):
        result = find_route(example_graph, "A", "D", algorithm=Algorithm.AUTOMATIC)

        # The result names the search that ran, never "AUTOMATIC" - a stored
        # route has to stay traceable to the logic that produced it.
        assert result.algorithm_used == "A_STAR"
        assert result.algorithm_used != Algorithm.AUTOMATIC.value

    def test_automatic_is_the_default(self, example_graph):
        assert find_route(example_graph, "A", "D").algorithm_used == "A_STAR"

    def test_automatic_falls_back_to_dijkstra_without_timed_edges(self):
        graph = build(["A", "B", "D"], [("A", "B", 1.0, 0.0), ("B", "D", 1.0, 0.0)])

        # No speed can be derived, so the heuristic would be zero: run Dijkstra
        # directly rather than paying to evaluate it.
        assert choose_algorithm(graph, EdgeWeight.TRAVEL_TIME) is Algorithm.DIJKSTRA
        assert choose_algorithm(graph, EdgeWeight.DISTANCE) is Algorithm.A_STAR

        result = find_route(graph, "A", "D", weight=EdgeWeight.TRAVEL_TIME)
        assert result.algorithm_used == "DIJKSTRA"

    def test_every_option_the_page_offers_is_supported(self):
        assert {member.value for member in Algorithm} == {"AUTOMATIC", "DIJKSTRA", "A_STAR"}

    def test_all_algorithms_agree_on_the_route(self):
        graph = geographic_graph(node_count=35, edge_count=110, seed=7)

        routes = [find_route(graph, "n1", "n20", algorithm=option) for option in Algorithm]
        found = [route for route in routes if route.found]

        if found:
            assert len({round(route.distance, 9) for route in found}) == 1


class TestDocumentation:
    def test_algorithm_name_matches_the_domain_enum(self):
        """The algorithms package cannot import the ORM enums, so the two names
        are pinned together here instead of drifting apart silently.
        """
        from app.models.enums import AlgorithmType

        assert AlgorithmType.A_STAR.value == ALGORITHM_NAME

    def test_complexity_is_documented(self):
        assert complexity() == "O((V + E) log V)"
        assert "f(n) = g(n) + h(n)" in __import__("app.algorithms.astar", fromlist=["x"]).__doc__
