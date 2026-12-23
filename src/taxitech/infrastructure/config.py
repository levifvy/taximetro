"""Dynamic hot-reloadable JSON fare configuration loader."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from taxitech.core.exceptions import InvalidFareConfigError
from taxitech.core.models import Fare
from taxitech.infrastructure.logger import get_logger

DEFAULT_FARE = Fare()


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            suffix=".tmp",
            delete=False,
        ) as tmp_file:
            tmp_path = tmp_file.name
            json.dump(payload, tmp_file, indent=2, ensure_ascii=False)
            tmp_file.write("\n")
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


class ConfigLoader:
    """Loads and atomically updates fare configuration from a JSON file."""

    def __init__(self, config_path: Path | str = "config/config.json") -> None:
        self.config_path = Path(config_path)
        self._logger = get_logger("taxitech.config")
        self._last_valid_fare: Fare = DEFAULT_FARE

        if not self.config_path.exists():
            _atomic_write_json(self.config_path, DEFAULT_FARE.to_dict())
            self._logger.info("Archivo de configuración creado con tarifas por defecto: %s", self.config_path)
        else:
            try:
                self._last_valid_fare = self.load_fare()
            except InvalidFareConfigError as exc:
                self._logger.error(
                    "Configuración inicial inválida en %s (%s). Se mantienen tarifas por defecto.",
                    self.config_path,
                    exc,
                )

    def load_fare(self) -> Fare:
        """Read and validate fare configuration directly from disk."""
        if not self.config_path.exists():
            _atomic_write_json(self.config_path, DEFAULT_FARE.to_dict())
            self._last_valid_fare = DEFAULT_FARE
            return DEFAULT_FARE

        try:
            raw_text = self.config_path.read_text(encoding="utf-8")
            data = json.loads(raw_text)
            if not isinstance(data, dict):
                raise InvalidFareConfigError("El archivo de configuración debe contener un objeto JSON.")
            fare = Fare.from_dict(data)
        except InvalidFareConfigError:
            raise
        except (OSError, json.JSONDecodeError, TypeError, ValueError) as exc:
            raise InvalidFareConfigError(f"Error al leer la configuración de tarifas: {exc}") from exc

        self._last_valid_fare = fare
        return fare

    def get_effective_fare(self) -> Fare:
        """Return live fare from disk, falling back to last valid fare if corrupted."""
        try:
            return self.load_fare()
        except InvalidFareConfigError as exc:
            self._logger.error(
                "No se pudo cargar la configuración de tarifas en %s (%s). "
                "Usando última tarifa válida: stopped=%.4f, moving=%.4f %s.",
                self.config_path,
                exc,
                self._last_valid_fare.stopped_rate,
                self._last_valid_fare.moving_rate,
                self._last_valid_fare.currency,
            )
            return self._last_valid_fare

    def update_fare(
        self,
        stopped_rate: float,
        moving_rate: float,
        currency: str = "EUR",
        speed_threshold_kmh: float = 20.0,
    ) -> Fare:
        """Validate and atomically persist updated fare rates."""
        new_fare = Fare(
            stopped_rate=stopped_rate,
            moving_rate=moving_rate,
            currency=currency,
            speed_threshold_kmh=speed_threshold_kmh,
        )
        _atomic_write_json(self.config_path, new_fare.to_dict())
        self._last_valid_fare = new_fare
        self._logger.info(
            "Tarifas actualizadas: stopped=%.4f, moving=%.4f, currency=%s, threshold=%.1f km/h",
            new_fare.stopped_rate,
            new_fare.moving_rate,
            new_fare.currency,
            new_fare.speed_threshold_kmh,
        )
        return new_fare
