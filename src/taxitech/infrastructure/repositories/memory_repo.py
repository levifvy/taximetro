"""Thread-safe in-memory ride repository."""

from __future__ import annotations

import copy
import threading
from datetime import date
from typing import Optional

from taxitech.core.enums import RideStatus
from taxitech.core.models import DailySummary, Ride
from taxitech.infrastructure.repositories.base import RideRepository, compute_daily_summary


class InMemoryRideRepository(RideRepository):
    """Volatile dictionary-backed repository suitable for Phase 1 and unit tests."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._rides: dict[str, Ride] = {}

    def save(self, ride: Ride) -> None:
        with self._lock:
            self._rides[ride.ride_id] = copy.deepcopy(ride)

    def get_by_id(self, ride_id: str) -> Optional[Ride]:
        with self._lock:
            ride = self._rides.get(ride_id)
            return copy.deepcopy(ride) if ride is not None else None

    def list_all(
        self,
        target_date: Optional[date] = None,
        only_finished: bool = False,
        limit: Optional[int] = None,
        offset: int = 0,
    ) -> list[Ride]:
        with self._lock:
            items = list(self._rides.values())
            if only_finished:
                items = [r for r in items if r.status == RideStatus.FINISHED]
            if target_date is not None:
                items = [r for r in items if r.start_time.date() == target_date]
            items.sort(key=lambda r: r.start_time, reverse=True)
            safe_offset = max(0, offset)
            if limit is not None:
                items = items[safe_offset : safe_offset + max(0, limit)]
            else:
                items = items[safe_offset:]
            return [copy.deepcopy(r) for r in items]

    def get_daily_summary(self, target_date: Optional[date] = None) -> DailySummary:
        effective_date = target_date or date.today()
        with self._lock:
            return compute_daily_summary(list(self._rides.values()), effective_date)
