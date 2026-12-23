"""Unit & smoke tests for Vercel/Render cloud deployment, /tmp routing, and ride rehydration."""

from __future__ import annotations

import logging
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

from taxitech.bootstrap import build_container
from taxitech.core.enums import RideStatus
from taxitech.infrastructure.logger import setup_logger
from taxitech.infrastructure.repositories.file_repo import FileRideRepository
from taxitech.services.taximeter import TaximeterService
from tests.conftest import FakeClock, close_logger_handlers


class TestCloudDeployment:
    """Verify Vercel entrypoint, /tmp isolation, resilient logging, and active-ride rehydration."""

    def test_root_app_entrypoint_serves_core_routes(
        self, tmp_path: Path, monkeypatch
    ) -> None:
        monkeypatch.setenv("TAXITECH_STORAGE", "sql")
        monkeypatch.setenv("TAXITECH_DATA_DIR", str(tmp_path / "data"))
        monkeypatch.setenv("TAXITECH_LOG_DIR", str(tmp_path / "logs"))
        monkeypatch.setenv("TAXITECH_CONFIG_PATH", str(tmp_path / "config" / "config.json"))
        monkeypatch.setenv("TAXITECH_DB_URL", f"sqlite:///{(tmp_path / 'data' / 'vercel.db').as_posix()}")
        monkeypatch.setenv("TAXITECH_SECRET_KEY", "vercel-smoke-secret-key")

        import app as vercel_entry

        try:
            assert vercel_entry.app.title == "TaxiTech Solutions API"
            with TestClient(vercel_entry.app) as client:
                home = client.get("/")
                assert home.status_code == 200
                assert "text/html" in home.headers.get("content-type", "")

                favicon = client.get("/favicon.ico")
                assert favicon.status_code == 200
                assert len(favicon.content) > 0

                health = client.get("/api/v1/health")
                assert health.status_code == 200
                assert health.json()["status"] == "ok"
        finally:
            close_logger_handlers("taxitech")

    def test_vercel_env_routes_mutable_state_to_tempdir_and_protects_repo_config(
        self, tmp_path: Path, monkeypatch
    ) -> None:
        repo_config = Path("config/config.json")
        original_config_bytes = repo_config.read_bytes() if repo_config.exists() else None

        for var in (
            "TAXITECH_STORAGE",
            "TAXITECH_DATA_DIR",
            "TAXITECH_LOG_DIR",
            "TAXITECH_CONFIG_PATH",
            "TAXITECH_DB_URL",
            "DATABASE_URL",
        ):
            monkeypatch.delenv(var, raising=False)

        monkeypatch.setenv("VERCEL", "1")
        monkeypatch.setenv("TAXITECH_SECRET_KEY", "vercel-tmp-secret")
        monkeypatch.setattr(tempfile, "gettempdir", lambda: str(tmp_path))

        container = build_container(console_log_level=logging.CRITICAL)
        try:
            resolved_cfg = Path(container.config_loader.config_path).resolve()
            assert tmp_path.resolve() in resolved_cfg.parents
            assert resolved_cfg.exists()

            # Mutating fares on Vercel writes to /tmp copy and leaves repo config untouched
            updated = container.taximeter_service.update_fare_config(
                stopped_rate=0.09, moving_rate=0.19, currency="EUR", speed_threshold_kmh=22.0
            )
            assert updated.stopped_rate == 0.09
            assert container.config_loader.load_fare().moving_rate == 0.19

            # Confirm data directory lives under tmp_path
            repo_db = getattr(container.repository, "db_url", "")
            if repo_db:
                assert tmp_path.as_posix().lower() in repo_db.lower() or str(tmp_path).lower() in repo_db.lower()

            if original_config_bytes is not None:
                assert repo_config.read_bytes() == original_config_bytes
        finally:
            container.close()
            close_logger_handlers("taxitech")

    def test_logger_survives_readonly_oserror(
        self, tmp_path: Path, monkeypatch
    ) -> None:
        def _fail_mkdir(self, *args, **kwargs):  # type: ignore[no-untyped-def]
            raise OSError("Read-only file system")

        monkeypatch.setattr(Path, "mkdir", _fail_mkdir)
        logger = setup_logger(
            log_dir=tmp_path / "ro_logs",
            log_file="cannot_write.log",
            console_level=logging.CRITICAL,
            file_level=logging.INFO,
        )
        try:
            logger.info("Mensaje en filesystem de solo lectura")
            assert len(logger.handlers) >= 1
        finally:
            close_logger_handlers(logger.name)

    def test_taximeter_service_rehydrates_active_ride_across_restarts(
        self, tmp_path: Path
    ) -> None:
        json_path = tmp_path / "rides_serverless.json"
        csv_path = tmp_path / "rides_serverless.csv"
        clock = FakeClock(start=1000.0)

        repo1 = FileRideRepository(json_path=json_path, csv_path=csv_path)
        service1 = TaximeterService(repository=repo1, clock=clock, rehydrate_active=True)
        started = service1.start_ride(driver_username="taxista")
        clock.advance(10.0)
        service1.change_status(RideStatus.MOVING)
        clock.advance(20.0)
        repo1.close()

        # Simulate cold-start / new serverless container reading same repository
        clock2 = FakeClock(start=2000.0)
        repo2 = FileRideRepository(json_path=json_path, csv_path=csv_path)
        try:
            service2 = TaximeterService(repository=repo2, clock=clock2, rehydrate_active=True)
            assert service2.current_ride is not None
            assert service2.current_ride.ride_id == started.ride_id
            assert service2.current_ride.status == RideStatus.MOVING

            clock2.advance(5.0)
            finished = service2.finish_ride()
            assert finished.ride_id == started.ride_id
            assert finished.status == RideStatus.FINISHED
            assert finished.stopped_seconds == 10.0
            assert finished.moving_seconds == 5.0
            assert finished.total_cost == 0.45  # 10*0.02 + 5*0.05
            assert service2.current_ride is None
        finally:
            repo2.close()
