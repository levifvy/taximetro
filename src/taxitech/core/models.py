"""Core domain models for TaxiTech Solutions."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Optional

from taxitech.core.enums import PaymentMethod, PaymentStatus, RideStatus, UserRole
from taxitech.core.exceptions import InvalidFareConfigError


def _validate_positive_float(value: Any, field_name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise InvalidFareConfigError(f"El campo '{field_name}' debe ser un número válido.")
    parsed = float(value)
    if not math.isfinite(parsed) or parsed <= 0:
        raise InvalidFareConfigError(f"El campo '{field_name}' debe ser un número finito mayor que 0.")
    return parsed


def _validate_non_negative_float(value: Any, field_name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise InvalidFareConfigError(f"El campo '{field_name}' debe ser un número válido.")
    parsed = float(value)
    if not math.isfinite(parsed) or parsed < 0:
        raise InvalidFareConfigError(f"El campo '{field_name}' debe ser un número finito mayor o igual que 0.")
    return parsed


def _parse_datetime(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        return datetime.fromisoformat(value)
    raise ValueError(f"No se puede convertir a datetime: {value!r}")


@dataclass(frozen=True)
class Fare:
    """Immutable fare snapshot matching EMT Madrid June 2025 defaults."""

    stopped_rate: float = 0.02
    moving_rate: float = 0.05
    currency: str = "EUR"
    speed_threshold_kmh: float = 20.0

    def __post_init__(self) -> None:
        stopped = _validate_positive_float(self.stopped_rate, "stopped_rate")
        moving = _validate_positive_float(self.moving_rate, "moving_rate")
        threshold = _validate_non_negative_float(self.speed_threshold_kmh, "speed_threshold_kmh")
        if not isinstance(self.currency, str) or not self.currency.strip():
            raise InvalidFareConfigError("El campo 'currency' debe ser una cadena no vacía.")

        object.__setattr__(self, "stopped_rate", stopped)
        object.__setattr__(self, "moving_rate", moving)
        object.__setattr__(self, "currency", self.currency.strip().upper())
        object.__setattr__(self, "speed_threshold_kmh", threshold)

    def to_dict(self) -> dict[str, Any]:
        return {
            "stopped_rate": self.stopped_rate,
            "moving_rate": self.moving_rate,
            "currency": self.currency,
            "speed_threshold_kmh": self.speed_threshold_kmh,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Fare:
        if not isinstance(data, dict):
            raise InvalidFareConfigError("La configuración de tarifas debe ser un objeto JSON.")
        return cls(
            stopped_rate=data.get("stopped_rate", 0.02),
            moving_rate=data.get("moving_rate", 0.05),
            currency=data.get("currency", "EUR"),
            speed_threshold_kmh=data.get("speed_threshold_kmh", 20.0),
        )


@dataclass
class Ride:
    """Represents a single taxi ride and its accumulated durations and cost."""

    ride_id: str
    fare: Fare = field(default_factory=Fare)
    status: RideStatus = RideStatus.STOPPED
    start_time: datetime = field(default_factory=datetime.now)
    end_time: Optional[datetime] = None
    stopped_seconds: float = 0.0
    moving_seconds: float = 0.0
    total_cost: float = 0.0
    driver_username: str = "taxista"
    created_at: datetime = field(default_factory=datetime.now)
    payment_status: PaymentStatus = PaymentStatus.PENDING
    payment_method: Optional[str] = None
    payment_reference: Optional[str] = None
    paid_at: Optional[datetime] = None
    tip_amount: float = 0.0

    @property
    def total_duration_seconds(self) -> float:
        return self.stopped_seconds + self.moving_seconds

    def to_dict(self) -> dict[str, Any]:
        return {
            "ride_id": self.ride_id,
            "fare": self.fare.to_dict(),
            "status": self.status.value if isinstance(self.status, RideStatus) else str(self.status),
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat() if self.end_time is not None else None,
            "stopped_seconds": round(float(self.stopped_seconds), 3),
            "moving_seconds": round(float(self.moving_seconds), 3),
            "total_duration_seconds": round(float(self.total_duration_seconds), 3),
            "total_cost": round(float(self.total_cost), 2),
            "driver_username": self.driver_username,
            "created_at": self.created_at.isoformat(),
            "payment_status": (
                self.payment_status.value
                if isinstance(self.payment_status, PaymentStatus)
                else str(self.payment_status)
            ),
            "payment_method": self.payment_method,
            "payment_reference": self.payment_reference,
            "paid_at": self.paid_at.isoformat() if self.paid_at is not None else None,
            "tip_amount": round(float(self.tip_amount), 2),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Ride:
        fare_raw = data.get("fare", {})
        fare = fare_raw if isinstance(fare_raw, Fare) else Fare.from_dict(fare_raw)
        status_raw = data.get("status", RideStatus.STOPPED)
        status = status_raw if isinstance(status_raw, RideStatus) else RideStatus(status_raw)
        end_raw = data.get("end_time")
        payment_status_raw = data.get("payment_status", PaymentStatus.PENDING)
        payment_status = (
            payment_status_raw
            if isinstance(payment_status_raw, PaymentStatus)
            else PaymentStatus(payment_status_raw)
        )
        paid_at_raw = data.get("paid_at")
        return cls(
            ride_id=str(data["ride_id"]),
            fare=fare,
            status=status,
            start_time=_parse_datetime(data["start_time"]),
            end_time=_parse_datetime(end_raw) if end_raw is not None else None,
            stopped_seconds=float(data.get("stopped_seconds", 0.0)),
            moving_seconds=float(data.get("moving_seconds", 0.0)),
            total_cost=float(data.get("total_cost", 0.0)),
            driver_username=str(data.get("driver_username", "taxista")),
            created_at=_parse_datetime(data["created_at"]) if data.get("created_at") else datetime.now(),
            payment_status=payment_status,
            payment_method=data.get("payment_method"),
            payment_reference=data.get("payment_reference"),
            paid_at=_parse_datetime(paid_at_raw) if paid_at_raw is not None else None,
            tip_amount=float(data.get("tip_amount", 0.0)),
        )


@dataclass
class RidePreview:
    """Non-mutating live snapshot of an active ride."""

    ride_id: str
    status: RideStatus
    start_time: datetime
    stopped_seconds: float
    moving_seconds: float
    total_duration_seconds: float
    stopped_cost: float
    moving_cost: float
    total_cost: float
    current_rate: float
    driver_username: str
    fare: Fare

    def to_dict(self) -> dict[str, Any]:
        return {
            "ride_id": self.ride_id,
            "status": self.status.value if isinstance(self.status, RideStatus) else str(self.status),
            "start_time": self.start_time.isoformat(),
            "stopped_seconds": round(float(self.stopped_seconds), 3),
            "moving_seconds": round(float(self.moving_seconds), 3),
            "total_duration_seconds": round(float(self.total_duration_seconds), 3),
            "stopped_cost": round(float(self.stopped_cost), 2),
            "moving_cost": round(float(self.moving_cost), 2),
            "total_cost": round(float(self.total_cost), 2),
            "current_rate": float(self.current_rate),
            "driver_username": self.driver_username,
            "fare": self.fare.to_dict(),
        }


@dataclass
class DailySummary:
    """Aggregated cash reconciliation summary for a single calendar date."""

    target_date: date
    total_rides: int
    total_revenue: float
    total_stopped_seconds: float
    total_moving_seconds: float
    total_duration_seconds: float
    average_fare: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "target_date": self.target_date.isoformat(),
            "total_rides": int(self.total_rides),
            "total_revenue": round(float(self.total_revenue), 2),
            "total_stopped_seconds": round(float(self.total_stopped_seconds), 3),
            "total_moving_seconds": round(float(self.total_moving_seconds), 3),
            "total_duration_seconds": round(float(self.total_duration_seconds), 3),
            "average_fare": round(float(self.average_fare), 2),
        }


@dataclass
class User:
    """Authenticated operator or administrator record (stores password hash only)."""

    username: str
    password_hash: str
    role: UserRole = UserRole.DRIVER
    full_name: str = "Conductor TaxiTech"
    created_at: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> dict[str, Any]:
        return {
            "username": self.username,
            "password_hash": self.password_hash,
            "role": self.role.value if isinstance(self.role, UserRole) else str(self.role),
            "full_name": self.full_name,
            "created_at": self.created_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> User:
        role_raw = data.get("role", UserRole.DRIVER)
        role = role_raw if isinstance(role_raw, UserRole) else UserRole(role_raw)
        created_raw = data.get("created_at")
        return cls(
            username=str(data["username"]),
            password_hash=str(data["password_hash"]),
            role=role,
            full_name=str(data.get("full_name", "Conductor TaxiTech")),
            created_at=_parse_datetime(created_raw) if created_raw else datetime.now(),
        )


@dataclass
class PaymentTransaction:
    """Represents a sandbox payment attempt or approved transaction for a ride."""

    transaction_id: str
    ride_id: str
    method: PaymentMethod
    status: PaymentStatus
    ride_amount: float
    tip_amount: float = 0.0
    total_charged: float = 0.0
    currency: str = "EUR"
    card_brand: Optional[str] = None
    card_last4: Optional[str] = None
    cardholder_name: Optional[str] = None
    bizum_phone_masked: Optional[str] = None
    amount_tendered: Optional[float] = None
    change_due: Optional[float] = None
    authorization_code: Optional[str] = None
    failure_code: Optional[str] = None
    failure_reason: Optional[str] = None
    is_sandbox: bool = True
    processed_at: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> dict[str, Any]:
        return {
            "transaction_id": self.transaction_id,
            "ride_id": self.ride_id,
            "method": self.method.value if isinstance(self.method, PaymentMethod) else str(self.method),
            "status": self.status.value if isinstance(self.status, PaymentStatus) else str(self.status),
            "ride_amount": round(float(self.ride_amount), 2),
            "tip_amount": round(float(self.tip_amount), 2),
            "total_charged": round(float(self.total_charged), 2),
            "currency": self.currency,
            "card_brand": self.card_brand,
            "card_last4": self.card_last4,
            "cardholder_name": self.cardholder_name,
            "bizum_phone_masked": self.bizum_phone_masked,
            "amount_tendered": round(float(self.amount_tendered), 2) if self.amount_tendered is not None else None,
            "change_due": round(float(self.change_due), 2) if self.change_due is not None else None,
            "authorization_code": self.authorization_code,
            "failure_code": self.failure_code,
            "failure_reason": self.failure_reason,
            "is_sandbox": bool(self.is_sandbox),
            "processed_at": self.processed_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PaymentTransaction:
        method_raw = data["method"]
        method = method_raw if isinstance(method_raw, PaymentMethod) else PaymentMethod(method_raw)
        status_raw = data["status"]
        status = status_raw if isinstance(status_raw, PaymentStatus) else PaymentStatus(status_raw)
        processed_raw = data.get("processed_at")
        return cls(
            transaction_id=str(data["transaction_id"]),
            ride_id=str(data["ride_id"]),
            method=method,
            status=status,
            ride_amount=float(data.get("ride_amount", 0.0)),
            tip_amount=float(data.get("tip_amount", 0.0)),
            total_charged=float(data.get("total_charged", 0.0)),
            currency=str(data.get("currency", "EUR")),
            card_brand=data.get("card_brand"),
            card_last4=data.get("card_last4"),
            cardholder_name=data.get("cardholder_name"),
            bizum_phone_masked=data.get("bizum_phone_masked"),
            amount_tendered=(
                float(data["amount_tendered"]) if data.get("amount_tendered") is not None else None
            ),
            change_due=float(data["change_due"]) if data.get("change_due") is not None else None,
            authorization_code=data.get("authorization_code"),
            failure_code=data.get("failure_code"),
            failure_reason=data.get("failure_reason"),
            is_sandbox=bool(data.get("is_sandbox", True)),
            processed_at=_parse_datetime(processed_raw) if processed_raw else datetime.now(),
        )
