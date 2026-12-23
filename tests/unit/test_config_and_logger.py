"""Unit tests for ConfigLoader dynamic JSON handling and UTF-8 logging."""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest

from taxitech.core.exceptions import InvalidFareConfigError
from taxitech.infrastructure.config import ConfigLoader
from taxitech.infrastructure.logger import setup_logger
from tests.conftest import close_logger_handlers


class TestConfigLoader:
    """Verify auto-creation, hot reload, atomic updates, and corruption fallback."""

    def test_auto_creates_default_config_json(self, tmp_path: Path) -> None:
        cfg_path = tmp_path / "nested" / "config.json"
        assert not cfg_path.exists()

        loader = ConfigLoader(config_path=cfg_path)
        assert cfg_path.exists()

        raw = json.loads(cfg_path.read_text(encoding="utf-8"))
        assert raw["stopped_rate"] == 0.02
        assert raw["moving_rate"] == 0.05
        assert raw["currency"] == "EUR"

        fare = loader.load_fare()
        assert fare.stopped_rate == 0.02
        assert fare.moving_rate == 0.05

    def test_loads_updated_values_dynamically_from_disk(self, config_loader: ConfigLoader) -> None:
        config_loader.config_path.write_text(
            json.dumps(
                {
                    "stopped_rate": 0.035,
                    "moving_rate": 0.075,
                    "currency": "EUR",
                    "speed_threshold_kmh": 22.0,
                }
            ),
            encoding="utf-8",
        )
        fare = config_loader.load_fare()
        assert fare.stopped_rate == 0.035
        assert fare.moving_rate == 0.075
        assert fare.speed_threshold_kmh == 22.0

    def test_atomic_update_fare_persists_and_validates(self, config_loader: ConfigLoader) -> None:
        updated = config_loader.update_fare(
            stopped_rate=0.03,
            moving_rate=0.06,
            currency="EUR",
            speed_threshold_kmh=25.0,
        )
        assert updated.stopped_rate == 0.03
        assert updated.moving_rate == 0.06
        assert config_loader.load_fare() == updated

        with pytest.raises(InvalidFareConfigError):
            config_loader.update_fare(stopped_rate=-0.01, moving_rate=0.06)

        # Previous valid file remains untouched after rejected update
        assert config_loader.load_fare() == updated

    def test_corrupt_json_raises_on_load_and_falls_back_on_effective(
        self, config_loader: ConfigLoader
    ) -> None:
        initial = config_loader.update_fare(stopped_rate=0.04, moving_rate=0.09)
        assert config_loader.get_effective_fare() == initial

        config_loader.config_path.write_text("{ invalid json !!!", encoding="utf-8")
        with pytest.raises(InvalidFareConfigError):
            config_loader.load_fare()

        fallback = config_loader.get_effective_fare()
        assert fallback == initial

    def test_invalid_values_json_raises_invalid_fare_config(
        self, config_loader: ConfigLoader
    ) -> None:
        config_loader.config_path.write_text(
            json.dumps({"stopped_rate": 0, "moving_rate": -5}), encoding="utf-8"
        )
        with pytest.raises(InvalidFareConfigError):
            config_loader.load_fare()


class TestLogger:
    """Verify UTF-8 rotating file logger creation and level formatting."""

    def test_setup_logger_writes_utf8_spanish_and_emoji(self, tmp_path: Path) -> None:
        log_dir = tmp_path / "logs"
        logger = setup_logger(
            log_dir=log_dir,
            log_file="taxitech_test.log",
            console_level=logging.CRITICAL,
            file_level=logging.INFO,
        )
        try:
            logger.info("Carrera iniciada en estación Atocha 🚖 tarifa 0.02 €/s")
            logger.warning("Aviso de tráfico intenso: transición rápida")
            logger.error("Error simulado de configuración inválida")
            for handler in logger.handlers:
                handler.flush()
        finally:
            close_logger_handlers(logger.name)

        log_path = log_dir / "taxitech_test.log"
        assert log_path.exists()
        content = log_path.read_text(encoding="utf-8")
        assert "INFO" in content
        assert "WARNING" in content
        assert "ERROR" in content
        assert "estación Atocha 🚖 tarifa 0.02 €/s" in content
        assert "transición rápida" in content
        assert "configuración inválida" in content
