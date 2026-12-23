"""Structured rotating logger setup for TaxiTech Solutions."""

from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
LOG_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


def setup_logger(
    log_dir: Path | str = "logs",
    log_file: str = "taxitech.log",
    console_level: int = logging.WARNING,
    file_level: int = logging.INFO,
) -> logging.Logger:
    """Configure the root 'taxitech' logger with UTF-8 rotating file and console handlers."""
    target_dir = Path(log_dir)
    logger = logging.getLogger("taxitech")
    logger.setLevel(min(console_level, file_level, logging.INFO))
    logger.propagate = False

    # Cleanly remove and close previous handlers to prevent duplicates and Windows file locks.
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        try:
            handler.close()
        except OSError:
            pass

    formatter = logging.Formatter(fmt=LOG_FORMAT, datefmt=LOG_DATE_FORMAT)

    try:
        target_dir.mkdir(parents=True, exist_ok=True)
        log_path = target_dir / log_file
        file_handler = RotatingFileHandler(
            filename=log_path,
            maxBytes=1_048_576,
            backupCount=5,
            encoding="utf-8",
        )
        file_handler.setLevel(file_level)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    except OSError:
        # Read-only serverless filesystems skip file logging and rely on stderr.
        pass

    console_handler = logging.StreamHandler(stream=sys.stderr)
    console_handler.setLevel(console_level)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    return logger


def get_logger(name: str = "taxitech") -> logging.Logger:
    """Return a named logger under the TaxiTech namespace."""
    return logging.getLogger(name)
