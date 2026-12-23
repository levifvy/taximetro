"""Domain exception hierarchy for TaxiTech Solutions."""


class TaximeterError(Exception):
    """Base exception for all TaxiTech domain and operational errors."""


class RideAlreadyActiveError(TaximeterError):
    """Raised when attempting to start a ride while another ride is active."""


class NoActiveRideError(TaximeterError):
    """Raised when an operation requires an active ride and none exists."""


class InvalidStatusTransitionError(TaximeterError):
    """Raised when attempting an invalid ride status transition."""


class InvalidFareConfigError(TaximeterError):
    """Raised when fare configuration parameters are missing or invalid."""


class AuthenticationError(TaximeterError):
    """Raised when authentication, token verification, or password change fails."""
