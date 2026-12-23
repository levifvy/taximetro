"""Repository interfaces and concrete persistence backends."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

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

if TYPE_CHECKING:
    from taxitech.infrastructure.repositories.db_repo import SQLRideRepository
    from taxitech.infrastructure.repositories.payment_repo import SQLPaymentRepository
    from taxitech.infrastructure.repositories.user_repo import SQLUserRepository

__all__ = [
    "FilePaymentRepository",
    "FileRideRepository",
    "InMemoryPaymentRepository",
    "InMemoryRideRepository",
    "JsonUserRepository",
    "PaymentRepository",
    "RideRepository",
    "SQLPaymentRepository",
    "SQLRideRepository",
    "SQLUserRepository",
    "UserRepository",
]


def __getattr__(name: str) -> Any:
    if name == "SQLRideRepository":
        from taxitech.infrastructure.repositories.db_repo import SQLRideRepository

        return SQLRideRepository
    if name == "SQLUserRepository":
        from taxitech.infrastructure.repositories.user_repo import SQLUserRepository

        return SQLUserRepository
    if name == "SQLPaymentRepository":
        from taxitech.infrastructure.repositories.payment_repo import SQLPaymentRepository

        return SQLPaymentRepository
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
