"""Repository interfaces and concrete persistence backends."""

from taxitech.infrastructure.repositories.base import RideRepository
from taxitech.infrastructure.repositories.db_repo import SQLRideRepository
from taxitech.infrastructure.repositories.file_repo import FileRideRepository
from taxitech.infrastructure.repositories.memory_repo import InMemoryRideRepository
from taxitech.infrastructure.repositories.user_repo import (
    JsonUserRepository,
    SQLUserRepository,
    UserRepository,
)

__all__ = [
    "FileRideRepository",
    "InMemoryRideRepository",
    "JsonUserRepository",
    "RideRepository",
    "SQLRideRepository",
    "SQLUserRepository",
    "UserRepository",
]
