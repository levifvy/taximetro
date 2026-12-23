"""Shared pytest fixtures and deterministic test helpers for TaxiTech TTX-247."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Iterator

import pytest

from taxitech.bootstrap import AppContainer, build_container
from taxitech.core.models import Fare
from taxitech.infrastructure.config import ConfigLoader
from taxitech.infrastructure.repositories.db_repo import SQLRideRepository
from taxitech.infrastructure.repositories.file_repo import FileRideRepository
from taxitech.infrastructure.repositories.memory_repo import InMemoryRideRepository
from taxitech.infrastructure.repositories.user_repo import SQLUserRepository
from taxitech.services.auth import AuthService
from taxitech.services.taximeter import TaximeterService


class FakeClock:
    """Deterministic monotonic clock callable for time-dependent tests."""

    def __init__(self, start: float = 1000.0) -> None:
        self._now = float(start)

    @property
    def now(self) -> float:
        return self._now

    def advance(self, seconds: float) -> float:
        if seconds < 0:
            raise ValueError("FakeClock cannot move backwards")
        self._now += float(seconds)
        return self._now

    def __call__(self) -> float:
        return self._now


def close_logger_handlers(logger_name: str = "taxitech") -> None:
    """Close and detach file handlers so Windows releases temp .log locks."""
    logger = logging.getLogger(logger_name)
    for handler in list(logger.handlers):
        try:
            handler.flush()
            handler.close()
        finally:
            logger.removeHandler(handler)


@pytest.fixture
def fake_clock() -> FakeClock:
    """Provide a deterministic monotonic clock starting at 1000.0s."""
    return FakeClock(start=1000.0)


@pytest.fixture
def default_fare() -> Fare:
    """EMT Madrid June 2025 reference fare."""
    return Fare(
        stopped_rate=0.02,
        moving_rate=0.05,
        currency="EUR",
        speed_threshold_kmh=20.0,
    )


@pytest.fixture
def memory_repo() -> Iterator[InMemoryRideRepository]:
    """Provide a fresh in-memory ride repository."""
    repo = InMemoryRideRepository()
    try:
        yield repo
    finally:
        repo.close()


@pytest.fixture
def file_repo(tmp_path: Path) -> Iterator[FileRideRepository]:
    """Provide a JSON/CSV file-backed ride repository rooted in tmp_path."""
    json_path = tmp_path / "data" / "rides_history.json"
    csv_path = tmp_path / "data" / "rides_history.csv"
    repo = FileRideRepository(json_path=json_path, csv_path=csv_path)
    try:
        yield repo
    finally:
        repo.close()


@pytest.fixture
def sql_repo(tmp_path: Path) -> Iterator[SQLRideRepository]:
    """Provide a SQLite-backed ride repository in tmp_path with clean disposal."""
    db_file = tmp_path / "data" / "taxitech.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    repo = SQLRideRepository(db_url=db_url)
    try:
        yield repo
    finally:
        repo.close()


@pytest.fixture
def config_loader(tmp_path: Path) -> ConfigLoader:
    """Provide a ConfigLoader pointing to an isolated tmp_path config file."""
    return ConfigLoader(config_path=tmp_path / "config" / "config.json")


@pytest.fixture
def taximeter_service(
    memory_repo: InMemoryRideRepository,
    config_loader: ConfigLoader,
    fake_clock: FakeClock,
) -> TaximeterService:
    """Provide a TaximeterService wired with FakeClock, memory repo, and temp config."""
    return TaximeterService(
        repository=memory_repo,
        config_loader=config_loader,
        clock=fake_clock,
    )


@pytest.fixture
def auth_service(tmp_path: Path, fake_clock: FakeClock) -> Iterator[AuthService]:
    """Provide an AuthService backed by an isolated SQLite UserRepository."""
    db_file = tmp_path / "auth" / "users.db"
    user_repo = SQLUserRepository(db_url=f"sqlite:///{db_file.as_posix()}")
    service = AuthService(
        user_repository=user_repo,
        secret_key="test-secret-key-taxitech-2025",
        max_failed_attempts=3,
        lockout_seconds=60.0,
        clock=fake_clock,
    )
    service.ensure_default_users()
    try:
        yield service
    finally:
        user_repo.close()


@pytest.fixture
def app_container(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[AppContainer]:
    """Provide a fully wired SQLite AppContainer isolated inside tmp_path."""
    monkeypatch.setenv("TAXITECH_SECRET_KEY", "integration-test-secret-key")
    db_file = tmp_path / "data" / "taxitech_api.db"
    container = build_container(
        storage="sql",
        config_path=str(tmp_path / "config" / "config.json"),
        db_url=f"sqlite:///{db_file.as_posix()}",
        data_dir=str(tmp_path / "data"),
        log_dir=str(tmp_path / "logs"),
        console_log_level=logging.CRITICAL,
    )
    try:
        yield container
    finally:
        container.close()
        close_logger_handlers("taxitech")
