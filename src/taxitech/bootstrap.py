"""Composition root / dependency container builder for TaxiTech Solutions."""

from __future__ import annotations

import logging
import os
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from taxitech.infrastructure.config import ConfigLoader
from taxitech.infrastructure.logger import setup_logger
from taxitech.infrastructure.repositories.base import RideRepository
from taxitech.infrastructure.repositories.file_repo import FileRideRepository
from taxitech.infrastructure.repositories.memory_repo import InMemoryRideRepository
from taxitech.infrastructure.repositories.payment_repo import (
    FilePaymentRepository,
    InMemoryPaymentRepository,
    PaymentRepository,
)
from taxitech.infrastructure.repositories.user_repo import (
    JsonUserRepository,
    UserRepository,
)
from taxitech.services.auth import AuthService
from taxitech.services.payment import PaymentService
from taxitech.services.taximeter import TaximeterService


@dataclass
class AppContainer:
    """Holds wired infrastructure and application services for any interface."""

    storage: str
    config_loader: ConfigLoader
    repository: RideRepository
    user_repository: UserRepository
    auth_service: AuthService
    taximeter_service: TaximeterService
    logger: logging.Logger
    payment_repository: PaymentRepository
    payment_service: PaymentService

    def close(self) -> None:
        """Dispose repository resources cleanly (critical for SQLite locks on Windows)."""
        self.repository.close()
        self.payment_repository.close()
        self.user_repository.close()


def build_container(
    storage: Optional[str] = None,
    config_path: Optional[str] = None,
    db_url: Optional[str] = None,
    data_dir: Optional[str] = None,
    log_dir: Optional[str] = None,
    console_log_level: int = logging.WARNING,
) -> AppContainer:
    """Build and wire the full application container from arguments or environment variables."""
    resolved_storage = (storage or os.getenv("TAXITECH_STORAGE") or "file").strip().lower()
    is_vercel = bool(os.getenv("VERCEL"))
    tmp_root = Path(tempfile.gettempdir()) / "taxitech"

    env_data_dir = os.getenv("TAXITECH_DATA_DIR")
    if data_dir or env_data_dir:
        resolved_data_dir = Path(data_dir or env_data_dir)
    elif is_vercel:
        resolved_data_dir = tmp_root / "data"
    else:
        resolved_data_dir = Path("data")

    env_config_path = os.getenv("TAXITECH_CONFIG_PATH")
    if config_path or env_config_path:
        resolved_config_path = Path(config_path or env_config_path)
    elif is_vercel:
        resolved_config_path = tmp_root / "config" / "config.json"
        bundled_config = Path("config/config.json")
        if not resolved_config_path.exists() and bundled_config.exists():
            try:
                resolved_config_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(bundled_config, resolved_config_path)
            except OSError:
                pass
    else:
        resolved_config_path = Path("config/config.json")

    env_log_dir = os.getenv("TAXITECH_LOG_DIR")
    if log_dir or env_log_dir:
        resolved_log_dir = Path(log_dir or env_log_dir)
    elif is_vercel:
        resolved_log_dir = tmp_root / "logs"
    else:
        resolved_log_dir = Path("logs")
    resolved_db_url = (
        db_url
        or os.getenv("DATABASE_URL")
        or os.getenv("TAXITECH_DB_URL")
        or f"sqlite:///{(resolved_data_dir / 'taxitech.db').as_posix()}"
    )

    logger = setup_logger(log_dir=resolved_log_dir, console_level=console_log_level)
    config_loader = ConfigLoader(config_path=resolved_config_path)

    repository: RideRepository
    user_repository: UserRepository
    payment_repository: PaymentRepository

    if resolved_storage == "memory":
        repository = InMemoryRideRepository()
        user_repository = JsonUserRepository(users_path=resolved_data_dir / "users.json")
        payment_repository = InMemoryPaymentRepository()
    elif resolved_storage == "file":
        repository = FileRideRepository(
            json_path=resolved_data_dir / "rides_history.json",
            csv_path=resolved_data_dir / "rides_history.csv",
        )
        user_repository = JsonUserRepository(users_path=resolved_data_dir / "users.json")
        payment_repository = FilePaymentRepository(json_path=resolved_data_dir / "payments_history.json")
    elif resolved_storage == "sql":
        from taxitech.infrastructure.repositories.db_repo import SQLRideRepository
        from taxitech.infrastructure.repositories.payment_repo import SQLPaymentRepository
        from taxitech.infrastructure.repositories.user_repo import SQLUserRepository

        sql_rides = SQLRideRepository(db_url=resolved_db_url)
        repository = sql_rides
        user_repository = SQLUserRepository(db_url=resolved_db_url, engine=sql_rides.engine)
        payment_repository = SQLPaymentRepository(db_url=resolved_db_url, engine=sql_rides.engine)
    else:
        raise ValueError(
            f"Tipo de almacenamiento no soportado: {resolved_storage!r}. Use 'memory', 'file' o 'sql'."
        )

    auth_service = AuthService(
        user_repository=user_repository,
        secret_key=os.getenv("TAXITECH_SECRET_KEY"),
    )
    auth_service.ensure_default_users()

    taximeter_service = TaximeterService(
        repository=repository,
        config_loader=config_loader,
    )
    payment_service = PaymentService(
        ride_repository=repository,
        payment_repository=payment_repository,
    )

    logger.info("Contenedor TaxiTech inicializado (storage=%s).", resolved_storage)
    return AppContainer(
        storage=resolved_storage,
        config_loader=config_loader,
        repository=repository,
        user_repository=user_repository,
        auth_service=auth_service,
        taximeter_service=taximeter_service,
        logger=logger,
        payment_repository=payment_repository,
        payment_service=payment_service,
    )
