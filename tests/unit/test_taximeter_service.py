"""Unit tests for TaximeterService lifecycle, previews, hot fares, and summaries."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta

import pytest

from taxitech.core.enums import RideStatus
from taxitech.core.exceptions import (
    InvalidStatusTransitionError,
    NoActiveRideError,
    RideAlreadyActiveError,
)
from taxitech.infrastructure.config import ConfigLoader
from taxitech.services.taximeter import TaximeterService
from tests.conftest import FakeClock


class TestTaximeterService:
    """Verify state transitions, fare snapshots, chaining, and reporting."""

    def test_full_ride_lifecycle_and_exact_fare(
        self, taximeter_service: TaximeterService, fake_clock: FakeClock
    ) -> None:
        ride = taximeter_service.start_ride(driver_username="taxista")
        assert ride.status == RideStatus.STOPPED
        assert ride.driver_username == "taxista"

        # 10s stopped -> 0.20 €
        fake_clock.advance(10.0)
        taximeter_service.change_status(RideStatus.MOVING)

        # 20s moving -> 1.00 €
        fake_clock.advance(20.0)
        taximeter_service.change_status(RideStatus.STOPPED)

        # 5s stopped -> 0.10 €
        fake_clock.advance(5.0)
        taximeter_service.change_status(RideStatus.MOVING)

        # 15s moving -> 0.75 €
        fake_clock.advance(15.0)
        finished = taximeter_service.finish_ride()

        assert finished.status == RideStatus.FINISHED
        assert finished.end_time is not None
        assert finished.stopped_seconds == pytest.approx(15.0)
        assert finished.moving_seconds == pytest.approx(35.0)
        assert finished.total_duration_seconds == pytest.approx(50.0)
        assert finished.total_cost == 2.05  # 0.30 + 1.75
        assert taximeter_service.current_ride is None

    def test_chained_multiple_rides_without_restart(
        self, taximeter_service: TaximeterService, fake_clock: FakeClock
    ) -> None:
        # Ride 1: 10s stopped (0.20) + 10s moving (0.50) = 0.70
        r1 = taximeter_service.start_ride()
        fake_clock.advance(10.0)
        taximeter_service.change_status(RideStatus.MOVING)
        fake_clock.advance(10.0)
        f1 = taximeter_service.finish_ride()

        # Idle gap between rides must NOT count toward ride 2
        fake_clock.advance(300.0)

        # Ride 2: 20s stopped (0.40) + 40s moving (2.00) = 2.40
        r2 = taximeter_service.start_ride()
        fake_clock.advance(20.0)
        taximeter_service.change_status(RideStatus.MOVING)
        fake_clock.advance(40.0)
        f2 = taximeter_service.finish_ride()

        assert r1.ride_id != r2.ride_id
        assert f1.total_cost == 0.70
        assert f2.total_cost == 2.40
        assert f2.stopped_seconds == pytest.approx(20.0)
        assert f2.moving_seconds == pytest.approx(40.0)

        history = taximeter_service.get_history()
        assert len(history) == 2
        assert {r.ride_id for r in history} == {f1.ride_id, f2.ride_id}

    def test_error_guards_for_invalid_operations(
        self, taximeter_service: TaximeterService
    ) -> None:
        with pytest.raises(NoActiveRideError):
            taximeter_service.change_status(RideStatus.MOVING)
        with pytest.raises(NoActiveRideError):
            taximeter_service.finish_ride()

        taximeter_service.start_ride()
        with pytest.raises(RideAlreadyActiveError):
            taximeter_service.start_ride()

        with pytest.raises(InvalidStatusTransitionError):
            taximeter_service.change_status(RideStatus.FINISHED)

    def test_idempotent_same_status_transition_preserves_elapsed_time(
        self, taximeter_service: TaximeterService, fake_clock: FakeClock
    ) -> None:
        taximeter_service.start_ride()
        fake_clock.advance(7.0)
        taximeter_service.change_status(RideStatus.STOPPED)
        fake_clock.advance(8.0)
        taximeter_service.change_status(RideStatus.MOVING)
        fake_clock.advance(10.0)
        taximeter_service.change_status(RideStatus.MOVING)
        fake_clock.advance(10.0)
        finished = taximeter_service.finish_ride()

        assert finished.stopped_seconds == pytest.approx(15.0)
        assert finished.moving_seconds == pytest.approx(20.0)
        assert finished.total_cost == 1.30  # 0.30 + 1.00

    def test_live_preview_is_non_mutating(
        self, taximeter_service: TaximeterService, fake_clock: FakeClock
    ) -> None:
        assert taximeter_service.get_current_preview() is None
        assert taximeter_service.get_current_fare_preview() == 0.0

        ride = taximeter_service.start_ride()
        fake_clock.advance(10.0)
        preview1 = taximeter_service.get_current_preview()
        assert preview1 is not None
        assert preview1.ride_id == ride.ride_id
        assert preview1.status == RideStatus.STOPPED
        assert preview1.stopped_seconds == pytest.approx(10.0)
        assert preview1.stopped_cost == 0.20
        assert preview1.moving_cost == 0.0
        assert preview1.total_cost == 0.20
        assert preview1.current_rate == 0.02
        assert taximeter_service.get_current_fare_preview() == 0.20

        # Calling preview twice must NOT double-count elapsed seconds
        preview2 = taximeter_service.get_current_preview()
        assert preview2 is not None
        assert preview2.stopped_seconds == pytest.approx(10.0)
        assert preview2.total_cost == 0.20

        # Underlying active ride counters stay uncorrupted before transition
        assert taximeter_service.current_ride is not None
        assert taximeter_service.current_ride.stopped_seconds == 0.0

        fake_clock.advance(5.0)
        taximeter_service.change_status(RideStatus.MOVING)
        fake_clock.advance(10.0)
        finished = taximeter_service.finish_ride()
        assert finished.stopped_seconds == pytest.approx(15.0)
        assert finished.moving_seconds == pytest.approx(10.0)
        assert finished.total_cost == 0.80

    def test_hot_fare_update_applies_only_to_next_ride(
        self,
        taximeter_service: TaximeterService,
        config_loader: ConfigLoader,
        fake_clock: FakeClock,
    ) -> None:
        # Start ride 1 under EMT defaults (0.02 / 0.05)
        taximeter_service.start_ride()
        fake_clock.advance(10.0)

        # Update fares mid-ride via service
        updated = taximeter_service.update_fare_config(
            stopped_rate=0.10, moving_rate=0.20, currency="EUR", speed_threshold_kmh=25.0
        )
        assert updated.stopped_rate == 0.10
        assert updated.moving_rate == 0.20

        # Active ride keeps original snapshot (0.02 / 0.05)
        fake_clock.advance(10.0)
        taximeter_service.change_status(RideStatus.MOVING)
        fake_clock.advance(10.0)
        ride1 = taximeter_service.finish_ride()
        assert ride1.fare.stopped_rate == 0.02
        assert ride1.fare.moving_rate == 0.05
        assert ride1.total_cost == 0.90  # 20*0.02 + 10*0.05

        # Next ride picks up updated fare (0.10 / 0.20)
        taximeter_service.start_ride()
        fake_clock.advance(10.0)
        taximeter_service.change_status(RideStatus.MOVING)
        fake_clock.advance(10.0)
        ride2 = taximeter_service.finish_ride()
        assert ride2.fare.stopped_rate == 0.10
        assert ride2.fare.moving_rate == 0.20
        assert ride2.total_cost == 3.00  # 10*0.10 + 10*0.20

        # Disk manual edit also applies to the NEXT ride without restart
        config_loader.config_path.write_text(
            json.dumps(
                {
                    "stopped_rate": 0.03,
                    "moving_rate": 0.06,
                    "currency": "EUR",
                    "speed_threshold_kmh": 18.0,
                }
            ),
            encoding="utf-8",
        )
        taximeter_service.start_ride()
        fake_clock.advance(10.0)
        ride3 = taximeter_service.finish_ride()
        assert ride3.fare.stopped_rate == 0.03
        assert ride3.total_cost == 0.30

    def test_daily_summary_and_history_ordering(
        self,
        taximeter_service: TaximeterService,
        fake_clock: FakeClock,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        base_dt = datetime.combine(date.today(), datetime.min.time()).replace(hour=9, minute=0)
        base_clock = fake_clock.now

        class _DeterministicDateTime:
            @classmethod
            def now(cls) -> datetime:
                return base_dt + timedelta(seconds=(fake_clock.now - base_clock))

        monkeypatch.setattr("taxitech.services.taximeter.datetime", _DeterministicDateTime)

        taximeter_service.start_ride()
        fake_clock.advance(10.0)  # 0.20
        first = taximeter_service.finish_ride()

        fake_clock.advance(1.0)
        taximeter_service.start_ride()
        fake_clock.advance(20.0)  # 0.40 stopped
        taximeter_service.change_status(RideStatus.MOVING)
        fake_clock.advance(10.0)  # 0.50 moving
        second = taximeter_service.finish_ride()

        summary = taximeter_service.get_daily_summary(target_date=date.today())
        assert summary.target_date == date.today()
        assert summary.total_rides == 2
        assert summary.total_revenue == 1.10
        assert summary.total_stopped_seconds == pytest.approx(30.0)
        assert summary.total_moving_seconds == pytest.approx(10.0)
        assert summary.total_duration_seconds == pytest.approx(40.0)
        assert summary.average_fare == 0.55

        history = taximeter_service.get_history()
        assert [r.ride_id for r in history] == [second.ride_id, first.ride_id]
