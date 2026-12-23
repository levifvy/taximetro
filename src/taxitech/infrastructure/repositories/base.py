"""Abstract ride repository interface and shared aggregation/CSV helpers."""

from __future__ import annotations

import csv
import io
from abc import ABC, abstractmethod
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional

from taxitech.core.enums import PaymentStatus, RideStatus
from taxitech.core.models import DailySummary, Ride

_TWO_DECIMALS = Decimal("0.01")

CSV_HEADERS = [
    "ride_id",
    "status",
    "driver_username",
    "start_time",
    "end_time",
    "stopped_seconds",
    "moving_seconds",
    "total_duration_seconds",
    "stopped_rate",
    "moving_rate",
    "currency",
    "total_cost",
    "payment_status",
    "payment_method",
    "payment_reference",
    "tip_amount",
]


def compute_daily_summary(rides: list[Ride], target_date: date) -> DailySummary:
    """Aggregate finished rides belonging to target_date into a DailySummary."""
    finished = [
        ride
        for ride in rides
        if ride.status == RideStatus.FINISHED and ride.start_time.date() == target_date
    ]
    total_rides = len(finished)
    if total_rides == 0:
        return DailySummary(
            target_date=target_date,
            total_rides=0,
            total_revenue=0.0,
            total_stopped_seconds=0.0,
            total_moving_seconds=0.0,
            total_duration_seconds=0.0,
            average_fare=0.0,
        )

    revenue_dec = sum((Decimal(str(r.total_cost)) for r in finished), Decimal("0.00"))
    revenue_quant = revenue_dec.quantize(_TWO_DECIMALS, rounding=ROUND_HALF_UP)
    avg_quant = (revenue_dec / Decimal(total_rides)).quantize(_TWO_DECIMALS, rounding=ROUND_HALF_UP)
    total_stopped = sum(float(r.stopped_seconds) for r in finished)
    total_moving = sum(float(r.moving_seconds) for r in finished)

    return DailySummary(
        target_date=target_date,
        total_rides=total_rides,
        total_revenue=float(revenue_quant),
        total_stopped_seconds=round(total_stopped, 3),
        total_moving_seconds=round(total_moving, 3),
        total_duration_seconds=round(total_stopped + total_moving, 3),
        average_fare=float(avg_quant),
    )


def format_rides_csv(rides: list[Ride]) -> str:
    """Serialize a list of rides into RFC-4180 UTF-8 CSV text."""
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)
    writer.writerow(CSV_HEADERS)
    for ride in rides:
        writer.writerow(
            [
                ride.ride_id,
                ride.status.value if isinstance(ride.status, RideStatus) else str(ride.status),
                ride.driver_username,
                ride.start_time.isoformat(),
                ride.end_time.isoformat() if ride.end_time is not None else "",
                f"{float(ride.stopped_seconds):.3f}",
                f"{float(ride.moving_seconds):.3f}",
                f"{float(ride.total_duration_seconds):.3f}",
                f"{float(ride.fare.stopped_rate):.4f}",
                f"{float(ride.fare.moving_rate):.4f}",
                ride.fare.currency,
                f"{float(ride.total_cost):.2f}",
                (
                    ride.payment_status.value
                    if isinstance(ride.payment_status, PaymentStatus)
                    else str(ride.payment_status)
                ),
                ride.payment_method or "",
                ride.payment_reference or "",
                f"{float(ride.tip_amount):.2f}",
            ]
        )
    return buffer.getvalue()


class RideRepository(ABC):
    """Contract for ride persistence backends."""

    @abstractmethod
    def save(self, ride: Ride) -> None:
        """Persist or update a ride record."""

    @abstractmethod
    def get_by_id(self, ride_id: str) -> Optional[Ride]:
        """Fetch a ride by its unique identifier."""

    @abstractmethod
    def list_all(
        self,
        target_date: Optional[date] = None,
        only_finished: bool = False,
        limit: Optional[int] = None,
        offset: int = 0,
    ) -> list[Ride]:
        """List rides sorted by start_time descending with optional filtering and pagination."""

    @abstractmethod
    def get_daily_summary(self, target_date: Optional[date] = None) -> DailySummary:
        """Return aggregated metrics for finished rides on target_date (defaults to today)."""

    def close(self) -> None:
        """Release underlying storage resources (no-op by default)."""
