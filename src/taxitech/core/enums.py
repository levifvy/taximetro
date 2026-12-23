"""Domain enumerations for TaxiTech Solutions."""

from enum import Enum


class RideStatus(str, Enum):
    """Lifecycle states of a taxi ride."""

    STOPPED = "STOPPED"
    MOVING = "MOVING"
    FINISHED = "FINISHED"


class UserRole(str, Enum):
    """Access control roles for operators and fleet administrators."""

    DRIVER = "DRIVER"
    ADMIN = "ADMIN"
