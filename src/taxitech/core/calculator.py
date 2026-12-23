"""Exact monetary fare calculator using Decimal and ROUND_HALF_UP."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

from taxitech.core.models import Fare, Ride

_TWO_DECIMALS = Decimal("0.01")


def _quantize_money(value: Decimal) -> Decimal:
    return value.quantize(_TWO_DECIMALS, rounding=ROUND_HALF_UP)


class FareCalculator:
    """Stateless calculator for segment, breakdown, and total ride costs."""

    @staticmethod
    def calculate_segment_cost(duration_seconds: float, is_moving: bool, fare: Fare) -> float:
        if duration_seconds < 0:
            raise ValueError("duration_seconds must be non-negative")
        rate = fare.moving_rate if is_moving else fare.stopped_rate
        raw_cost = Decimal(str(duration_seconds)) * Decimal(str(rate))
        return float(_quantize_money(raw_cost))

    @staticmethod
    def calculate_breakdown(
        stopped_seconds: float,
        moving_seconds: float,
        fare: Fare,
    ) -> tuple[float, float, float]:
        if stopped_seconds < 0:
            raise ValueError("stopped_seconds must be non-negative")
        if moving_seconds < 0:
            raise ValueError("moving_seconds must be non-negative")

        stopped_raw = Decimal(str(stopped_seconds)) * Decimal(str(fare.stopped_rate))
        moving_raw = Decimal(str(moving_seconds)) * Decimal(str(fare.moving_rate))
        stopped_cost = _quantize_money(stopped_raw)
        moving_cost = _quantize_money(moving_raw)
        total_cost = _quantize_money(stopped_raw + moving_raw)
        return float(stopped_cost), float(moving_cost), float(total_cost)

    @staticmethod
    def calculate_total_ride_cost(ride: Ride) -> float:
        _, _, total_cost = FareCalculator.calculate_breakdown(
            stopped_seconds=ride.stopped_seconds,
            moving_seconds=ride.moving_seconds,
            fare=ride.fare,
        )
        return total_cost
