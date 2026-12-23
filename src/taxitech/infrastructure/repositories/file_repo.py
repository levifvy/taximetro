"""Atomic JSON + CSV ride repository for local file persistence."""

from __future__ import annotations

import json
import os
import tempfile
import threading
from datetime import date
from pathlib import Path
from typing import Optional

from taxitech.core.enums import RideStatus
from taxitech.core.models import DailySummary, Ride
from taxitech.infrastructure.repositories.base import (
    RideRepository,
    compute_daily_summary,
    format_rides_csv,
)


def _atomic_write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            dir=path.parent,
            suffix=".tmp",
            delete=False,
        ) as tmp_file:
            tmp_path = tmp_file.name
            tmp_file.write(content)
            tmp_file.flush()
            os.fsync(tmp_file.fileno())
        os.replace(tmp_path, path)
    except Exception:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
        raise


class FileRideRepository(RideRepository):
    """Persists rides atomically to JSON and automatically mirrors finished rides to CSV."""

    def __init__(
        self,
        json_path: Path | str = "data/rides_history.json",
        csv_path: Optional[Path | str] = "data/rides_history.csv",
    ) -> None:
        self.json_path = Path(json_path)
        self.csv_path = Path(csv_path) if csv_path is not None else None
        self._lock = threading.RLock()

        if not self.json_path.exists():
            _atomic_write_text(self.json_path, "[]\n")

    def _load_all_unlocked(self) -> list[Ride]:
        if not self.json_path.exists():
            return []
        raw_text = self.json_path.read_text(encoding="utf-8").strip()
        if not raw_text:
            return []
        data = json.loads(raw_text)
        if not isinstance(data, list):
            raise ValueError(f"Se esperaba una lista JSON en {self.json_path}")
        return [Ride.from_dict(item) for item in data]

    def _persist_unlocked(self, rides: list[Ride]) -> None:
        rides_sorted = sorted(rides, key=lambda r: r.start_time, reverse=True)
        payload = json.dumps([r.to_dict() for r in rides_sorted], indent=2, ensure_ascii=False) + "\n"
        _atomic_write_text(self.json_path, payload)

        if self.csv_path is not None:
            finished = [r for r in rides_sorted if r.status == RideStatus.FINISHED]
            _atomic_write_text(self.csv_path, format_rides_csv(finished))

    def save(self, ride: Ride) -> None:
        with self._lock:
            rides = self._load_all_unlocked()
            snapshot = Ride.from_dict(ride.to_dict())
            updated = False
            for idx, existing in enumerate(rides):
                if existing.ride_id == snapshot.ride_id:
                    rides[idx] = snapshot
                    updated = True
                    break
            if not updated:
                rides.append(snapshot)
            self._persist_unlocked(rides)

    def get_by_id(self, ride_id: str) -> Optional[Ride]:
        with self._lock:
            for ride in self._load_all_unlocked():
                if ride.ride_id == ride_id:
                    return ride
            return None

    def list_all(
        self,
        target_date: Optional[date] = None,
        only_finished: bool = False,
        limit: Optional[int] = None,
        offset: int = 0,
    ) -> list[Ride]:
        with self._lock:
            items = self._load_all_unlocked()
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
            return items

    def get_daily_summary(self, target_date: Optional[date] = None) -> DailySummary:
        effective_date = target_date or date.today()
        with self._lock:
            return compute_daily_summary(self._load_all_unlocked(), effective_date)

    def export_csv(self, target_date: Optional[date] = None) -> str:
        """Return UTF-8 RFC-4180 CSV content for finished rides (optionally filtered by date)."""
        rides = self.list_all(target_date=target_date, only_finished=True)
        return format_rides_csv(rides)
