"""Integration tests for InMemory, File (JSON/CSV), and SQL ride & user repositories."""

from __future__ import annotations

import csv
import io
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

from taxitech.core.enums import RideStatus, UserRole
from taxitech.core.models import Fare, Ride, User
from taxitech.infrastructure.repositories.base import RideRepository
from taxitech.infrastructure.repositories.db_repo import SQLRideRepository
from taxitech.infrastructure.repositories.file_repo import FileRideRepository
from taxitech.infrastructure.repositories.memory_repo import InMemoryRideRepository
from taxitech.infrastructure.repositories.user_repo import JsonUserRepository, SQLUserRepository


def _make_ride(
    ride_id: str,
    start_time: datetime,
    status: RideStatus = RideStatus.FINISHED,
    stopped_seconds: float = 10.0,
    moving_seconds: float = 20.0,
    total_cost: float = 1.20,
    driver_username: str = "taxista",
) -> Ride:
    end_time = start_time + timedelta(seconds=stopped_seconds + moving_seconds) if status == RideStatus.FINISHED else None
    return Ride(
        ride_id=ride_id,
        fare=Fare(stopped_rate=0.02, moving_rate=0.05),
        status=status,
        start_time=start_time,
        end_time=end_time,
        stopped_seconds=stopped_seconds,
        moving_seconds=moving_seconds,
        total_cost=total_cost,
        driver_username=driver_username,
        created_at=start_time,
    )


@pytest.fixture(params=["memory", "file", "sql"])
def any_ride_repo(request: pytest.FixtureRequest, tmp_path: Path):
    """Parametrized fixture yielding each RideRepository implementation."""
    kind = request.param
    if kind == "memory":
        repo: RideRepository = InMemoryRideRepository()
    elif kind == "file":
        repo = FileRideRepository(
            json_path=tmp_path / "file_rides.json",
            csv_path=tmp_path / "file_rides.csv",
        )
    else:
        db_file = tmp_path / "sql_rides.db"
        repo = SQLRideRepository(db_url=f"sqlite:///{db_file.as_posix()}")
    try:
        yield repo
    finally:
        repo.close()


class TestRideRepositoryContract:
    """Shared contract checks across InMemory, File, and SQL repositories."""

    def test_save_get_filter_paginate_and_daily_summary(
        self, any_ride_repo: RideRepository
    ) -> None:
        today = date.today()
        yesterday = today - timedelta(days=1)

        t1 = datetime.combine(today, datetime.min.time()).replace(hour=9, minute=0)
        t2 = datetime.combine(today, datetime.min.time()).replace(hour=10, minute=0)
        t3 = datetime.combine(today, datetime.min.time()).replace(hour=11, minute=0)
        t_prev = datetime.combine(yesterday, datetime.min.time()).replace(hour=18, minute=0)

        r1 = _make_ride("r-1", t1, RideStatus.FINISHED, 10.0, 20.0, 1.20)
        r2 = _make_ride("r-2", t2, RideStatus.MOVING, 5.0, 5.0, 0.0)
        r3 = _make_ride("r-3", t3, RideStatus.FINISHED, 30.0, 40.0, 2.60)
        r_prev = _make_ride("r-prev", t_prev, RideStatus.FINISHED, 15.0, 15.0, 1.05)

        for ride in (r1, r2, r3, r_prev):
            any_ride_repo.save(ride)

        loaded = any_ride_repo.get_by_id("r-3")
        assert loaded is not None
        assert loaded.ride_id == "r-3"
        assert loaded.total_cost == 2.60
        assert any_ride_repo.get_by_id("missing") is None

        all_desc = any_ride_repo.list_all()
        assert [r.ride_id for r in all_desc] == ["r-3", "r-2", "r-1", "r-prev"]

        today_finished = any_ride_repo.list_all(target_date=today, only_finished=True)
        assert [r.ride_id for r in today_finished] == ["r-3", "r-1"]

        paged = any_ride_repo.list_all(target_date=today, only_finished=False, limit=1, offset=1)
        assert [r.ride_id for r in paged] == ["r-2"]

        summary = any_ride_repo.get_daily_summary(target_date=today)
        assert summary.target_date == today
        assert summary.total_rides == 2
        assert summary.total_revenue == 3.80
        assert summary.total_stopped_seconds == pytest.approx(40.0)
        assert summary.total_moving_seconds == pytest.approx(60.0)
        assert summary.total_duration_seconds == pytest.approx(100.0)
        assert summary.average_fare == 1.90


class TestPersistenceAcrossRestarts:
    """Verify data survives closing and reopening File and SQL repositories."""

    def test_file_repo_persists_json_and_exports_utf8_csv(self, tmp_path: Path) -> None:
        json_path = tmp_path / "rides.json"
        csv_path = tmp_path / "rides.csv"
        today = date.today()
        t1 = datetime.combine(today, datetime.min.time()).replace(hour=12, minute=30)

        repo1 = FileRideRepository(json_path=json_path, csv_path=csv_path)
        repo1.save(_make_ride("persist-file-1", t1, RideStatus.FINISHED, 10.0, 20.0, 1.20))
        repo1.close()

        # Re-open from same paths simulating restart
        repo2 = FileRideRepository(json_path=json_path, csv_path=csv_path)
        try:
            loaded = repo2.get_by_id("persist-file-1")
            assert loaded is not None
            assert loaded.total_cost == 1.20

            csv_content = repo2.export_csv(target_date=today)
            rows = list(csv.reader(io.StringIO(csv_content)))
            assert len(rows) == 2
            assert any("ride_id" in col.lower() for col in rows[0])
            assert any("persist-file-1" in cell for cell in rows[1])
            assert csv_path.exists()
            assert "persist-file-1" in csv_path.read_text(encoding="utf-8")
        finally:
            repo2.close()

    def test_sql_repo_persists_and_releases_file_lock(self, tmp_path: Path) -> None:
        db_file = tmp_path / "persist.db"
        db_url = f"sqlite:///{db_file.as_posix()}"
        t1 = datetime.now().replace(microsecond=0)

        repo1 = SQLRideRepository(db_url=db_url)
        repo1.save(_make_ride("persist-sql-1", t1, RideStatus.FINISHED, 20.0, 30.0, 1.90))
        repo1.close()

        repo2 = SQLRideRepository(db_url=db_url)
        try:
            loaded = repo2.get_by_id("persist-sql-1")
            assert loaded is not None
            assert loaded.total_cost == 1.90
            assert loaded.stopped_seconds == pytest.approx(20.0)
            assert loaded.moving_seconds == pytest.approx(30.0)
        finally:
            repo2.close()

    def test_json_and_sql_user_repositories_persist(self, tmp_path: Path) -> None:
        user = User(
            username="carlos",
            password_hash="$argon2id$v=19$m=65536,t=3,p=4$fake$hash",
            role=UserRole.DRIVER,
            full_name="Carlos López",
        )

        # JSON UserRepository
        users_json = tmp_path / "users.json"
        jrepo1 = JsonUserRepository(users_path=users_json)
        jrepo1.save(user)
        jrepo1.close()

        jrepo2 = JsonUserRepository(users_path=users_json)
        try:
            loaded = jrepo2.get_by_username("carlos")
            assert loaded is not None
            assert loaded.full_name == "Carlos López"
            assert loaded.role == UserRole.DRIVER
            assert len(jrepo2.list_all()) == 1
        finally:
            jrepo2.close()

        # SQL UserRepository
        users_db = tmp_path / "users.db"
        db_url = f"sqlite:///{users_db.as_posix()}"
        srepo1 = SQLUserRepository(db_url=db_url)
        srepo1.save(user)
        srepo1.close()

        srepo2 = SQLUserRepository(db_url=db_url)
        try:
            loaded = srepo2.get_by_username("carlos")
            assert loaded is not None
            assert loaded.full_name == "Carlos López"
            assert loaded.password_hash == user.password_hash
            assert len(srepo2.list_all()) == 1
        finally:
            srepo2.close()
