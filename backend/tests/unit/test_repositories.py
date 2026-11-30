"""Repository behaviour: filters and ordering."""

import pytest

from app.models.enums import StationStatus
from app.models.fire_station import FireStation
from app.repositories import FireStationRepository


def make_station(**overrides) -> FireStation:
    defaults = dict(
        accepts_dispatch=True,
        name="Town Fire Station",
        address="1 Main Road",
        latitude=12.9634,
        longitude=77.5731,
        total_trucks=500,
        available_trucks=20,
        status=StationStatus.ACTIVE,
    )
    return FireStation(**{**defaults, **overrides})


@pytest.fixture
def stations(db):
    repo = FireStationRepository(db)
    town = make_station()
    post = make_station(
        name="Community Fire Post",
        address="2 Side Street",
        latitude=12.9700,
        longitude=77.5800,
        total_trucks=100,
        available_trucks=8,
    )
    full = make_station(
        name="Full Station",
        address="3 Far Lane",
        latitude=12.9500,
        longitude=77.5900,
        total_trucks=200,
        available_trucks=0,
        status=StationStatus.FULL,
    )
    repo.add_all([town, post, full])
    db.commit()
    return {"repo": repo, "town": town, "post": post, "full": full}


class TestStationRepository:
    def test_timestamps_are_populated_on_insert(self, stations):
        assert stations["town"].created_at is not None
        assert stations["town"].updated_at is not None

    def test_only_open_stations_with_a_free_emergency_bed(self, stations):
        names = {h.name for h in stations["repo"].list_accepting()}
        assert names == {"Town Fire Station", "Community Fire Post"}

    def test_the_box_returns_every_station_taking_dispatches(self, stations):
        found = stations["repo"].find_available_within_bounds(12.90, 13.00, 77.50, 77.60)
        assert len(found) == 2

    def test_stations_outside_the_box_are_excluded(self, stations):
        assert stations["repo"].find_available_within_bounds(0.0, 1.0, 0.0, 1.0) == []

    def test_suitability_depends_on_availability_alone(self, stations):
        town, post, full = stations["town"], stations["post"], stations["full"]

        # Both are open with a free available truck, so both are suitable.
        assert town.is_suitable() is True
        assert post.is_suitable() is True

        # No free available truck and not ACTIVE.
        assert full.is_suitable() is False


class TestStationSuitabilityRules:
    """The suitability rule itself: open + available trucks > 0 + facilities."""

    def test_suitable_when_open_with_a_free_emergency_bed(self, stations):
        assert stations["town"].is_suitable() is True
        assert stations["town"].unmet_requirements() == []

    def test_all_failing_rules_are_reported_not_just_the_first(self, db):
        from app.models.enums import UnmetRequirement

        # Closed and with no free available truck: two rules, both reported.
        hopeless = make_station(
            name="Closed Fire Post", available_trucks=0, status=StationStatus.INACTIVE
        )
        db.add(hopeless)
        db.commit()

        assert hopeless.unmet_requirements() == [
            UnmetRequirement.STATION_CLOSED,
            UnmetRequirement.NO_TRUCKS_AVAILABLE,
        ]

    def test_every_unmet_requirement_has_a_display_message(self):
        from app.models.enums import UnmetRequirement

        for requirement in UnmetRequirement:
            assert requirement.message
            assert requirement.message != requirement.value

    def test_list_ordered_sorts_by_name_and_can_filter_by_status(self, db, stations):
        repo = stations["repo"]

        assert [h.name for h in repo.list_ordered()] == [
            "Community Fire Post",
            "Full Station",
            "Town Fire Station",
        ]
        assert [h.name for h in repo.list_ordered(status=StationStatus.FULL)] == ["Full Station"]

    def test_duplicate_lookup_ignores_case_and_surrounding_space(self, stations):
        repo = stations["repo"]

        assert repo.get_by_name_and_address("  town fire station  ", "1 MAIN ROAD") is not None
        assert repo.get_by_name_and_address("Town Fire Station", "999 Nowhere") is None
