"""Validation rules on the request schemas."""

import pytest
from pydantic import ValidationError

from app.models.enums import StationStatus
from app.schemas import StationRequest


def station_payload(**overrides) -> dict:
    return {
        "name": "City Station",
        "address": "1 Main Road",
        "latitude": 12.9634,
        "longitude": 77.5731,
        "total_trucks": 500,
        "available_trucks": 20,
        "status": StationStatus.ACTIVE,
        **overrides,
    }


def messages(exc: ValidationError) -> list[str]:
    return [error["msg"] for error in exc.errors()]


class TestStationRequest:
    def test_accepts_a_consistent_payload(self):
        assert StationRequest(**station_payload()).total_trucks == 500

    def test_emergency_beds_cannot_exceed_total(self):
        with pytest.raises(ValidationError) as exc:
            StationRequest(**station_payload(total_trucks=10, available_trucks=20))
        assert any("Available trucks cannot exceed total trucks" in m for m in messages(exc.value))

    def test_rejects_impossible_coordinates(self):
        with pytest.raises(ValidationError) as exc:
            StationRequest(**station_payload(latitude=95.0, longitude=200.0))
        fields = {error["loc"][0] for error in exc.value.errors()}
        assert fields == {"latitude", "longitude"}

    def test_rejects_negative_bed_counts(self):
        with pytest.raises(ValidationError):
            StationRequest(**station_payload(available_trucks=-1))
