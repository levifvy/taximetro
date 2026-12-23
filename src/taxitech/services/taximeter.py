"""Thread-safe taximeter domain orchestration service."""

from __future__ import annotations

import copy
import os
import threading
import time
import uuid
from datetime import date, datetime
from typing import Callable, Optional

from taxitech.core.calculator import FareCalculator
from taxitech.core.enums import PaymentStatus, RideStatus
from taxitech.core.exceptions import (
    InvalidStatusTransitionError,
    NoActiveRideError,
    RideAlreadyActiveError,
)
from taxitech.core.models import DailySummary, Fare, Ride, RidePreview
from taxitech.infrastructure.config import ConfigLoader
from taxitech.infrastructure.logger import get_logger
from taxitech.infrastructure.repositories.base import RideRepository


class TaximeterService:
    """Manages active ride lifecycle, monotonic timing, fare previews, and history."""

    def __init__(
        self,
        repository: RideRepository,
        config_loader: Optional[ConfigLoader] = None,
        fare: Optional[Fare] = None,
        clock: Callable[[], float] = time.monotonic,
        rehydrate_active: Optional[bool] = None,
    ) -> None:
        self.repository = repository
        self.config_loader = config_loader
        if fare is not None:
            self.fare = fare
        elif config_loader is not None:
            self.fare = config_loader.get_effective_fare()
        else:
            self.fare = Fare()
        self._clock = clock
        self._lock = threading.RLock()
        self.current_ride: Optional[Ride] = None
        self._segment_start: Optional[float] = None
        self._rehydrate_active = (
            bool(os.getenv("VERCEL") or os.getenv("TAXITECH_REHYDRATE_ACTIVE"))
            if rehydrate_active is None
            else bool(rehydrate_active)
        )
        self._logger = get_logger("taxitech.service")
        self._rehydrate_if_needed()

    def _rehydrate_if_needed(self) -> None:
        """Restore the newest active ride from persistence when running in serverless mode."""
        if not self._rehydrate_active:
            return
        with self._lock:
            if self.current_ride is not None:
                return
            candidates = self.repository.list_all(only_finished=False, limit=5)
            for ride in candidates:
                if ride.status in (RideStatus.STOPPED, RideStatus.MOVING):
                    self.current_ride = copy.deepcopy(ride)
                    self._segment_start = self._clock()
                    self._logger.info(
                        "Carrera activa rehidratada desde persistencia: id=%s status=%s",
                        ride.ride_id,
                        ride.status.value,
                    )
                    break

    def _sync_active_ride_state(self) -> None:
        """Keep in-memory active ride synchronized with persistence in serverless mode."""
        if not self._rehydrate_active:
            return
        with self._lock:
            if self.current_ride is not None:
                persisted = self.repository.get_by_id(self.current_ride.ride_id)
                if persisted is None or persisted.status == RideStatus.FINISHED:
                    self._logger.info(
                        "Estado local sincronizado: carrera %s ya no está activa en persistencia.",
                        self.current_ride.ride_id,
                    )
                    self.current_ride = None
                    self._segment_start = None
            if self.current_ride is None:
                self._rehydrate_if_needed()

    def _compute_accumulated(self, ride: Ride, now: float) -> tuple[float, float]:
        elapsed = max(0.0, now - self._segment_start) if self._segment_start is not None else 0.0
        stopped = float(ride.stopped_seconds)
        moving = float(ride.moving_seconds)
        if ride.status == RideStatus.STOPPED:
            stopped += elapsed
        elif ride.status == RideStatus.MOVING:
            moving += elapsed
        return stopped, moving

    def get_active_fare(self) -> Fare:
        """Return active ride's locked fare snapshot, or latest effective tariff if idle."""
        with self._lock:
            if self.current_ride is not None:
                return self.current_ride.fare
            if self.config_loader is not None:
                self.fare = self.config_loader.get_effective_fare()
            return self.fare

    def start_ride(self, driver_username: str = "taxista") -> Ride:
        """Start a new ride in STOPPED state using the latest valid fare configuration."""
        with self._lock:
            self._sync_active_ride_state()
            if self.current_ride is not None:
                self._logger.warning(
                    "Intento de iniciar carrera con una carrera activa (%s).",
                    self.current_ride.ride_id,
                )
                raise RideAlreadyActiveError(
                    f"Ya hay una carrera activa ({self.current_ride.ride_id}). Finalícela antes de iniciar otra."
                )

            if self.config_loader is not None:
                self.fare = self.config_loader.get_effective_fare()

            ride = Ride(
                ride_id=f"TX-{uuid.uuid4().hex[:8].upper()}",
                fare=self.fare,
                status=RideStatus.STOPPED,
                start_time=datetime.now(),
                driver_username=driver_username,
            )
            self.current_ride = ride
            self._segment_start = self._clock()
            self.repository.save(ride)

            self._logger.info(
                "Carrera iniciada: id=%s driver=%s stopped_rate=%.4f moving_rate=%.4f %s",
                ride.ride_id,
                ride.driver_username,
                ride.fare.stopped_rate,
                ride.fare.moving_rate,
                ride.fare.currency,
            )
            return copy.deepcopy(ride)

    def change_status(self, new_status: RideStatus) -> Ride:
        """Transition active ride between STOPPED and MOVING (idempotent on same status)."""
        with self._lock:
            self._sync_active_ride_state()
            if self.current_ride is None:
                self._logger.warning("Intento de cambio de estado sin carrera activa.")
                raise NoActiveRideError("No hay ninguna carrera activa.")

            if not isinstance(new_status, RideStatus) or new_status not in (
                RideStatus.STOPPED,
                RideStatus.MOVING,
            ):
                self._logger.error("Transición de estado inválida solicitada: %r", new_status)
                raise InvalidStatusTransitionError(
                    f"Estado inválido para una carrera activa: {new_status!r}. Use STOPPED o MOVING."
                )

            if self.current_ride.status == new_status:
                return copy.deepcopy(self.current_ride)

            now = self._clock()
            stopped, moving = self._compute_accumulated(self.current_ride, now)
            previous_status = self.current_ride.status

            self.current_ride.stopped_seconds = stopped
            self.current_ride.moving_seconds = moving
            self.current_ride.status = new_status
            self.current_ride.total_cost = FareCalculator.calculate_total_ride_cost(self.current_ride)
            self._segment_start = now
            self.repository.save(self.current_ride)

            self._logger.info(
                "Cambio de estado en %s: %s -> %s (parado=%.2fs, marcha=%.2fs, coste=%.2f %s)",
                self.current_ride.ride_id,
                previous_status.value,
                new_status.value,
                stopped,
                moving,
                self.current_ride.total_cost,
                self.current_ride.fare.currency,
            )
            return copy.deepcopy(self.current_ride)

    def finish_ride(self) -> Ride:
        """Finalize active ride, persist exact total fare, and return the receipt snapshot."""
        with self._lock:
            self._sync_active_ride_state()
            if self.current_ride is None:
                self._logger.warning("Intento de finalizar carrera sin carrera activa.")
                raise NoActiveRideError("No hay ninguna carrera activa para finalizar.")

            now = self._clock()
            stopped, moving = self._compute_accumulated(self.current_ride, now)

            ride = self.current_ride
            ride.stopped_seconds = stopped
            ride.moving_seconds = moving
            ride.status = RideStatus.FINISHED
            ride.end_time = datetime.now()
            ride.total_cost = FareCalculator.calculate_total_ride_cost(ride)

            self.repository.save(ride)
            self.current_ride = None
            self._segment_start = None

            self._logger.info(
                "Carrera finalizada: id=%s driver=%s parado=%.2fs marcha=%.2fs total=%.2f %s",
                ride.ride_id,
                ride.driver_username,
                ride.stopped_seconds,
                ride.moving_seconds,
                ride.total_cost,
                ride.fare.currency,
            )
            return copy.deepcopy(ride)

    def get_current_preview(self) -> Optional[RidePreview]:
        """Return a non-mutating live preview of the active ride, or None if idle."""
        with self._lock:
            self._sync_active_ride_state()
            if self.current_ride is None:
                return None

            now = self._clock()
            ride = self.current_ride
            stopped, moving = self._compute_accumulated(ride, now)
            stopped_cost, moving_cost, total_cost = FareCalculator.calculate_breakdown(
                stopped_seconds=stopped,
                moving_seconds=moving,
                fare=ride.fare,
            )
            current_rate = (
                ride.fare.moving_rate if ride.status == RideStatus.MOVING else ride.fare.stopped_rate
            )
            return RidePreview(
                ride_id=ride.ride_id,
                status=ride.status,
                start_time=ride.start_time,
                stopped_seconds=stopped,
                moving_seconds=moving,
                total_duration_seconds=stopped + moving,
                stopped_cost=stopped_cost,
                moving_cost=moving_cost,
                total_cost=total_cost,
                current_rate=current_rate,
                driver_username=ride.driver_username,
                fare=ride.fare,
            )

    def get_current_fare_preview(self) -> float:
        """Return the current live fare amount in euros (0.0 when no ride is active)."""
        preview = self.get_current_preview()
        return preview.total_cost if preview is not None else 0.0

    def get_history(
        self,
        target_date: Optional[date] = None,
        only_finished: bool = True,
        limit: Optional[int] = None,
        offset: int = 0,
    ) -> list[Ride]:
        """Query persisted rides sorted newest first."""
        return self.repository.list_all(
            target_date=target_date,
            only_finished=only_finished,
            limit=limit,
            offset=offset,
        )

    def get_recent_finished_rides(self, limit: int = 10) -> list[Ride]:
        """Return newest finished rides regardless of calendar date/timezone."""
        return self.repository.list_all(
            target_date=None,
            only_finished=True,
            limit=limit,
            offset=0,
        )

    def get_pending_payment_ride(self) -> Optional[Ride]:
        """Return the newest finished ride awaiting payment (PENDING or FAILED)."""
        for ride in self.get_recent_finished_rides(limit=10):
            if ride.payment_status != PaymentStatus.PAID:
                return ride
        return None

    def get_daily_summary(self, target_date: Optional[date] = None) -> DailySummary:
        """Compute daily cash reconciliation summary from persisted finished rides."""
        return self.repository.get_daily_summary(target_date=target_date)

    def update_fare_config(
        self,
        stopped_rate: float,
        moving_rate: float,
        currency: str = "EUR",
        speed_threshold_kmh: float = 20.0,
    ) -> Fare:
        """Update tariffs for subsequent rides without mutating any active ride snapshot."""
        with self._lock:
            if self.config_loader is not None:
                new_fare = self.config_loader.update_fare(
                    stopped_rate=stopped_rate,
                    moving_rate=moving_rate,
                    currency=currency,
                    speed_threshold_kmh=speed_threshold_kmh,
                )
            else:
                new_fare = Fare(
                    stopped_rate=stopped_rate,
                    moving_rate=moving_rate,
                    currency=currency,
                    speed_threshold_kmh=speed_threshold_kmh,
                )
            self.fare = new_fare
            self._logger.info(
                "Tarifa configurada para próximas carreras: stopped=%.4f, moving=%.4f %s",
                new_fare.stopped_rate,
                new_fare.moving_rate,
                new_fare.currency,
            )
            return new_fare
