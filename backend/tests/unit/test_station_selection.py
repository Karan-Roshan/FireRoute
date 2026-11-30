"""Station selection: filtering, routing, ranking and the endpoint.

The rule under test throughout: a station is never chosen for being closest.
Proximity is one term of four, and it never overrides the hard filter.
"""

import pytest

from app.algorithms import RouteResult
from app.models.enums import StationStatus, UnmetRequirement
from app.models.fire_station import FireStation
from app.services.station_selection_service import (
    SUFFICIENT_AVAILABLE_TRUCKS,
    WEIGHT_CAPACITY,
    StationSelectionService,
    capacity_score,
    score_candidate,
)
from tests.helpers import seed_stations


def make_station(name: str, **overrides) -> FireStation:
    defaults = dict(
        address=f"{name} Road",
        latitude=12.97,
        longitude=77.59,
        total_trucks=200,
        available_trucks=10,
        accepts_dispatch=True,
        status=StationStatus.ACTIVE,
    )
    return FireStation(name=name, **{**defaults, **overrides})


def fake_route(distance: float, travel_time: float) -> RouteResult:
    """A route result standing in for a real search, so ranking can be tested
    on exact numbers rather than whatever the road grid happens to produce.
    """
    return RouteResult(
        path=("src", "mid", "dst"),
        distance=distance,
        travel_time=travel_time,
        algorithm_used="A_STAR",
    )


class TestHardFilter:
    """Steps 2-4. Failing any one disqualifies a station however close it is."""

    def test_the_worked_example(self):
        """Station A is nearest and is still rejected.

        A  3 km, 0 available trucks  -> reject
        B  5 km, 4 available trucks  -> candidate
        C  6 km, 8 available trucks  -> candidate
        """
        a = make_station("Station A", available_trucks=0)
        b = make_station("Station B", available_trucks=4)
        c = make_station("Station C", available_trucks=8)

        candidates, rejected = StationSelectionService.partition([a, b, c])

        assert [h.name for h in candidates] == ["Station B", "Station C"]
        assert [r.station.name for r in rejected] == ["Station A"]
        assert UnmetRequirement.NO_TRUCKS_AVAILABLE in rejected[0].reasons

    def test_zero_emergency_beds_is_rejected_however_near(self):
        nearest = make_station("Nearest", available_trucks=0)

        candidates, rejected = StationSelectionService.partition([nearest])

        assert candidates == []
        assert rejected[0].reasons == [UnmetRequirement.NO_TRUCKS_AVAILABLE]

    def test_a_closed_station_is_rejected(self):
        closed = make_station("Closed", status=StationStatus.INACTIVE)

        candidates, rejected = StationSelectionService.partition([closed])

        assert candidates == []
        assert UnmetRequirement.STATION_CLOSED in rejected[0].reasons

    def test_every_failed_rule_is_reported(self):
        hopeless = make_station("Hopeless", available_trucks=0, status=StationStatus.INACTIVE)

        _, rejected = StationSelectionService.partition([hopeless])

        # Every failing rule is listed, not just the first one found.
        assert set(rejected[0].reasons) == {
            UnmetRequirement.STATION_CLOSED,
            UnmetRequirement.NO_TRUCKS_AVAILABLE,
        }


class TestScoring:
    def test_capacity_saturates(self):
        """Headroom, not a truck count.

        One free truck could be taken while the fire truck is en route; twenty is
        no better for this fire than six.
        """
        assert capacity_score(0) == 0.0
        assert capacity_score(1) == pytest.approx(1 / SUFFICIENT_AVAILABLE_TRUCKS)
        assert capacity_score(SUFFICIENT_AVAILABLE_TRUCKS) == 1.0
        # Beyond the threshold, extra trucks change nothing.
        assert capacity_score(18) == capacity_score(28) == 1.0

    def test_lower_is_better(self):
        common = dict(max_travel_time=20.0, max_distance=20.0)

        quick = score_candidate(travel_time=5.0, distance=5.0, available_trucks=10, **common)
        slow = score_candidate(travel_time=20.0, distance=20.0, available_trucks=10, **common)

        assert quick < slow

    def test_more_capacity_improves_an_otherwise_identical_station(self):
        common = dict(travel_time=10.0, distance=10.0, max_travel_time=20.0, max_distance=20.0)

        assert score_candidate(available_trucks=5, **common) < score_candidate(
            available_trucks=1, **common
        )

    def test_a_single_candidate_scores_without_dividing_by_zero(self):
        """A lone candidate makes every maximum zero; the score must not divide by it."""
        score = score_candidate(
            travel_time=0.0,
            distance=0.0,
            available_trucks=0,
            max_travel_time=0.0,
            max_distance=0.0,
        )

        # Time and distance contribute nothing; only the capacity penalty
        # remains, at its full weight.
        assert score == pytest.approx(WEIGHT_CAPACITY)


class TestRanking:
    """Steps 6-7: the min-heap ordering."""

    def test_orders_by_ascending_score(self):
        routed = [
            (make_station("Far", available_trucks=10), fake_route(20.0, 30.0)),
            (make_station("Near", available_trucks=10), fake_route(3.0, 5.0)),
            (make_station("Middle", available_trucks=10), fake_route(9.0, 14.0)),
        ]

        ranked = StationSelectionService.rank(routed)

        assert [r.station.name for r in ranked] == ["Near", "Middle", "Far"]
        assert [r.score for r in ranked] == sorted(r.score for r in ranked)

    def test_the_nearest_station_does_not_always_win(self):
        """The whole point.

        The nearer station is down to its last truck; the one two minutes
        further has real headroom.
        """
        sparse = make_station("Nearer But Sparse", available_trucks=1)
        equipped = make_station("Further But Ready", available_trucks=12)

        ranked = StationSelectionService.rank(
            [(sparse, fake_route(4.0, 8.0)), (equipped, fake_route(5.5, 10.0))]
        )

        assert ranked[0].station.name == "Further But Ready"
        assert ranked[0].distance_km > ranked[1].distance_km

    def test_a_large_time_gap_still_beats_capacity(self):
        """Composite, not capacity-driven: minutes dominate when they differ."""
        close = make_station("Close", available_trucks=5)
        distant = make_station("Distant", available_trucks=40)

        ranked = StationSelectionService.rank(
            [(close, fake_route(3.0, 5.0)), (distant, fake_route(30.0, 45.0))]
        )

        assert ranked[0].station.name == "Close"

    def test_equal_beds_means_the_faster_station_wins(self):
        """Regression: capacity must not outrank a real time difference.

        18 trucks and 28 trucks are both ample, so the two-minute gap decides it.
        """
        more_beds_slower = make_station("More Trucks, Slower", available_trucks=28)
        fewer_beds_faster = make_station("Fewer Trucks, Faster", available_trucks=18)

        ranked = StationSelectionService.rank(
            [
                (more_beds_slower, fake_route(7.7, 11.8)),
                (fewer_beds_faster, fake_route(7.07, 9.4)),
            ]
        )

        assert ranked[0].station.name == "Fewer Trucks, Faster"

    def test_ranking_carries_the_route_through(self):
        ranked = StationSelectionService.rank([(make_station("Only"), fake_route(4.5, 8.0))])

        assert ranked[0].distance_km == pytest.approx(4.5)
        assert ranked[0].eta_minutes == pytest.approx(8.0)
        assert ranked[0].route.algorithm_used == "A_STAR"

    def test_no_candidates_ranks_to_nothing(self):
        assert StationSelectionService.rank([]) == []


class TestPipeline:
    """The whole thing, against the seeded stations and a real road network."""

    @pytest.fixture
    def service(self, db) -> StationSelectionService:
        seed_stations(db)
        return StationSelectionService(db)

    def test_selects_a_station_and_reports_the_route(self, service):
        result = service.select(12.9716, 77.5946)

        assert result.selected is not None
        assert result.selected.distance_km > 0
        assert result.selected.eta_minutes > 0
        assert result.algorithm_used in {"A_STAR", "DIJKSTRA"}
        assert result.network_source == "modelled-grid"

    def test_the_route_is_a_road_path_not_a_straight_line(self, service):
        from app.algorithms import haversine_distance_km

        result = service.select(12.9716, 77.5946)
        station = result.selected.station

        straight_line = haversine_distance_km(12.9716, 77.5946, station.latitude, station.longitude)

        # Travel follows road segments, so it can only be longer than the line.
        assert result.selected.distance_km >= straight_line
        assert len(result.selected.route.path) > 2

    def test_rejects_the_unsuitable_and_says_why(self, service):
        result = service.select(12.9716, 77.5946)

        assert result.rejected, "expected some stations to be ruled out"

        codes = {reason for rejection in result.rejected for reason in rejection.reasons}
        # Availability rules fire: a closed station, or one with no free truck.
        assert codes & {
            UnmetRequirement.STATION_CLOSED,
            UnmetRequirement.NO_TRUCKS_AVAILABLE,
        }

        for rejection in result.rejected:
            assert rejection.reasons or rejection.unreachable

    def test_alternatives_are_ordered_behind_the_selection(self, service):
        result = service.select(12.9716, 77.5946)

        scores = [result.selected.score] + [a.score for a in result.alternatives]
        assert scores == sorted(scores)

    def test_radius_limits_which_stations_are_considered(self, service):
        wide = service.select(12.9716, 77.5946, radius_km=50)
        narrow = service.select(12.9716, 77.5946, radius_km=3)

        assert narrow.considered < wide.considered

    def test_a_location_far_from_everything_still_gets_the_nearest_station(self, service):
        """The middle of the Arabian Sea: nothing near, so the search widens.

        A fire truck 400 km from care needs to be told where that care is, not
        that its arbitrary 25 km circle came up empty.
        """
        result = service.select(15.0, 70.0)

        assert result.selected is not None
        # None means the last step searched every station on file.
        assert result.search_radius_km is None
        assert result.selected.distance_km > 100

    def test_the_widened_search_reports_the_radius_it_used(self, service):
        near = service.select(12.9716, 77.5946, radius_km=25)

        # Bengaluru has stations inside the radius asked for, so no widening.
        assert near.search_radius_km == 25

    def test_no_selection_when_no_station_exists_at_all(self, db):
        from app.services.station_selection_service import StationSelectionService

        result = StationSelectionService(db).select(12.9716, 77.5946)

        assert result.selected is None
        assert result.considered == 0

    def test_rejects_an_impossible_radius(self, service):
        from app.exceptions.api_exceptions import BadRequestError

        with pytest.raises(BadRequestError):
            service.select(12.9716, 77.5946, radius_km=0)

        with pytest.raises(BadRequestError):
            service.select(12.9716, 77.5946, radius_km=10_000)
