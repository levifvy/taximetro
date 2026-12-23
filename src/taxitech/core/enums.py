"""Domain enumerations for TaxiTech Solutions."""

from enum import Enum


class RideStatus(str, Enum):
    """Lifecycle states of a taxi ride."""

    STOPPED = "STOPPED"
    MOVING = "MOVING"
    FINISHED = "FINISHED"


class UserRole(str, Enum):
    """Access control roles for drivers, passengers, and fleet administrators."""

    DRIVER = "DRIVER"
    PASSENGER = "PASSENGER"
    ADMIN = "ADMIN"


class PaymentMethod(str, Enum):
    """Supported sandbox payment methods for TaxiTech Pay."""

    CARD = "CARD"
    BIZUM = "BIZUM"
    CASH = "CASH"


class PaymentStatus(str, Enum):
    """Lifecycle payment statuses for rides and payment transactions."""

    PENDING = "PENDING"
    PAID = "PAID"
    FAILED = "FAILED"
