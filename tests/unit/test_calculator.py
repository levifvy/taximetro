"""Unit tests for Fare validation and FareCalculator decimal pricing logic."""

from __future__ import annotations

import math

import pytest

from taxitech.core.calculator import FareCalculator
from taxitech.core.enums import RideStatus
from taxitech.core.exceptions import InvalidFareConfigError
from taxitech.core.models import Fare, Ride


class TestFareCalculator:
    """Verify exact EMT Madrid rates, rounding rules, and error handling."""

    def test_default_emt_madrid_rates(self, default_fare: Fare) -> None:
        assert default_fare.stopped_rate == 0.02
        assert default_fare.moving_rate == 0.05
        assert default_fare.currency == "EUR"
        assert FareCalculator.calculate_segment_cost(10.0, False, default_fare) == 0.20
        assert FareCalculator.calculate_segment_cost(10.0, True, default_fare) == 0.50

    def test_zero_duration_returns_zero(self, default_fare: Fare) -> None:
        assert FareCalculator.calculate_segment_cost(0.0, False, default_fare) == 0.0
        assert FareCalculator.calculate_segment_cost(0.0, True, default_fare) == 0.0
        stopped_cost, moving_cost, total_cost = FareCalculator.calculate_breakdown(
            0.0, 0.0, default_fare
        )
        assert (stopped_cost, moving_cost, total_cost) == (0.0, 0.0, 0.0)

    def test_multi_segment_breakdown_and_total_ride_cost(self, default_fare: Fare) -> None:
        stopped_seconds = 120.0  # 120 * 0.02 = 2.40
        moving_seconds = 300.0   # 300 * 0.05 = 15.00
        stopped_cost, moving_cost, total_cost = FareCalculator.calculate_breakdown(
            stopped_seconds, moving_seconds, default_fare
        )
        assert stopped_cost == 2.40
        assert moving_cost == 15.00
        assert total_cost == 17.40

        ride = Ride(
            ride_id="ride-calc-1",
            fare=default_fare,
            status=RideStatus.FINISHED,
            stopped_seconds=stopped_seconds,
            moving_seconds=moving_seconds,
        )
        assert FareCalculator.calculate_total_ride_cost(ride) == 17.40

    def test_decimal_round_half_up_avoids_float_drift(self) -> None:
        # Under ROUND_HALF_EVEN, 0.025 -> 0.02; under ROUND_HALF_UP, 0.025 -> 0.03.
        half_up_fare = Fare(stopped_rate=0.025, moving_rate=0.005)
        assert FareCalculator.calculate_segment_cost(1.0, False, half_up_fare) == 0.03
        assert FareCalculator.calculate_segment_cost(1.0, True, half_up_fare) == 0.01

        # Classic decimal precision: unrounded raw decimals summed before final ROUND_HALF_UP
        emt = Fare(stopped_rate=0.02, moving_rate=0.05)
        assert FareCalculator.calculate_segment_cost(1.25, False, emt) == 0.03   # 0.025 -> 0.03
        assert FareCalculator.calculate_segment_cost(0.3, True, emt) == 0.02     # 0.015 -> 0.02
        stopped_cost, moving_cost, total_cost = FareCalculator.calculate_breakdown(
            1.25, 0.3, emt
        )
        assert stopped_cost == 0.03
        assert moving_cost == 0.02
        assert total_cost == 0.04  # exact Decimal(0.025) + Decimal(0.015) = 0.040

        # IEEE-754 float drift check: 0.2 + 0.1 == 0.30000000000000004 in binary float
        assert FareCalculator.calculate_breakdown(10.0, 2.0, emt) == (0.20, 0.10, 0.30)

    def test_custom_fare_rates(self) -> None:
        night_fare = Fare(stopped_rate=0.04, moving_rate=0.08, currency="EUR", speed_threshold_kmh=15.0)
        stopped_cost, moving_cost, total_cost = FareCalculator.calculate_breakdown(
            30.0, 45.0, night_fare
        )
        assert stopped_cost == 1.20
        assert moving_cost == 3.60
        assert total_cost == 4.80

    def test_negative_duration_raises_value_error(self, default_fare: Fare) -> None:
        with pytest.raises(ValueError):
            FareCalculator.calculate_segment_cost(-0.1, False, default_fare)
        with pytest.raises(ValueError):
            FareCalculator.calculate_segment_cost(-5.0, True, default_fare)
        with pytest.raises(ValueError):
            FareCalculator.calculate_breakdown(-1.0, 5.0, default_fare)
        with pytest.raises(ValueError):
            FareCalculator.calculate_breakdown(5.0, -1.0, default_fare)

    @pytest.mark.parametrize(
        "kwargs",
        [
            {"stopped_rate": 0.0, "moving_rate": 0.05},
            {"stopped_rate": -0.02, "moving_rate": 0.05},
            {"stopped_rate": 0.02, "moving_rate": 0.0},
            {"stopped_rate": 0.02, "moving_rate": -0.05},
            {"stopped_rate": math.nan, "moving_rate": 0.05},
            {"stopped_rate": 0.02, "moving_rate": math.nan},
            {"stopped_rate": math.inf, "moving_rate": 0.05},
            {"stopped_rate": 0.02, "moving_rate": -math.inf},
            {"stopped_rate": True, "moving_rate": 0.05},
            {"stopped_rate": 0.02, "moving_rate": False},
            {"stopped_rate": 0.02, "moving_rate": 0.05, "speed_threshold_kmh": -1.0},
            {"stopped_rate": 0.02, "moving_rate": 0.05, "speed_threshold_kmh": math.nan},
            {"stopped_rate": 0.02, "moving_rate": 0.05, "speed_threshold_kmh": math.inf},
            {"stopped_rate": 0.02, "moving_rate": 0.05, "speed_threshold_kmh": True},
        ],
    )
    def test_invalid_fare_config_raises(self, kwargs: dict[str, object]) -> None:
        with pytest.raises(InvalidFareConfigError):
            Fare(**kwargs)  # type: ignore[arg-type]

    def test_fare_round_trip_serialization(self, default_fare: Fare) -> None:
        data = default_fare.to_dict()
        restored = Fare.from_dict(data)
        assert restored == default_fare
