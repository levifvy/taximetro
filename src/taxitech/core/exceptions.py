"""Domain exception hierarchy for TaxiTech Solutions."""

from typing import Any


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


class AuthorizationError(TaximeterError):
    """Raised when an authenticated user lacks permission for an action."""


class UserAlreadyExistsError(TaximeterError):
    """Raised when attempting to create a user whose username already exists."""


class RideNotFoundError(TaximeterError):
    """Raised when a requested ride does not exist in persistence."""


class PaymentError(TaximeterError):
    """Base exception for payment processing errors."""


class PaymentValidationError(PaymentError):
    """Raised when payment input data fails validation checks."""


class RideAlreadyPaidError(PaymentError):
    """Raised when attempting to pay a ride that has already been paid."""


class PaymentDeclinedError(PaymentError):
    """Raised when the sandbox gateway declines a payment attempt."""

    def __init__(self, message: str, code: str = "PAYMENT_DECLINED", transaction: Any = None) -> None:
        super().__init__(message)
        self.code = code
        self.transaction = transaction
