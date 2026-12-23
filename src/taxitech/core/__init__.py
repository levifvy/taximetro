"""Core domain models, enums, exceptions, and fare calculation."""

from taxitech.core.calculator import FareCalculator
from taxitech.core.enums import RideStatus, UserRole
from taxitech.core.exceptions import (
    AuthenticationError,
    InvalidFareConfigError,
    InvalidStatusTransitionError,
    NoActiveRideError,
    RideAlreadyActiveError,
    TaximeterError,
)
from taxitech.core.models import DailySummary, Fare, Ride, RidePreview, User

__all__ = [
    "AuthenticationError",
    "DailySummary",
    "Fare",
    "FareCalculator",
    "InvalidFareConfigError",
    "InvalidStatusTransitionError",
    "NoActiveRideError",
    "Ride",
    "RideAlreadyActiveError",
    "RidePreview",
    "RideStatus",
    "TaximeterError",
    "User",
    "UserRole",
]
