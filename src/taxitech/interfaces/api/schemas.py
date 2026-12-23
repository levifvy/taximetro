"""Esquemas Pydantic v2 para la API REST v1 de TaxiTech."""

from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class FareResponse(BaseModel):
    """Representación serializada de una configuración tarifaria."""

    model_config = ConfigDict(extra="allow")

    stopped_rate: float
    moving_rate: float
    currency: str = "EUR"
    speed_threshold_kmh: float = 20.0


class FareUpdateRequest(BaseModel):
    """Solicitud para actualizar dinámicamente las tarifas activas."""

    model_config = ConfigDict(str_strip_whitespace=True)

    stopped_rate: float = Field(..., gt=0, allow_inf_nan=False)
    moving_rate: float = Field(..., gt=0, allow_inf_nan=False)
    currency: str = Field(default="EUR", min_length=1, max_length=10)
    speed_threshold_kmh: float = Field(default=20.0, ge=0, allow_inf_nan=False)

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        cleaned = value.strip().upper()
        if not cleaned:
            raise ValueError("La moneda no puede estar vacía.")
        return cleaned


class HealthResponse(BaseModel):
    """Estado de salud del servicio TaxiTech API."""

    status: str = "ok"
    service: str = "taxitech-api"
    version: str = "1.0.0"
    storage: str
    active_ride: bool
    fare: FareResponse


class LoginRequest(BaseModel):
    """Credenciales de inicio de sesión."""

    model_config = ConfigDict(str_strip_whitespace=True)

    username: str = Field(..., min_length=1, max_length=100)
    password: str = Field(..., min_length=1, max_length=256)


class LoginResponse(BaseModel):
    """Respuesta de autenticación exitosa con token Bearer."""

    access_token: str
    token_type: str = "bearer"
    username: str
    role: str
    full_name: str


class ChangePasswordRequest(BaseModel):
    """Solicitud de cambio de contraseña para el usuario autenticado."""

    current_password: str = Field(..., min_length=1, max_length=256)
    new_password: str = Field(..., min_length=1, max_length=256)


class UserPublicResponse(BaseModel):
    """Representación pública de un usuario sin exponer credenciales ni hashes."""

    username: str
    role: str
    full_name: str
    created_at: Optional[str] = None


class UserListResponse(BaseModel):
    """Listado de usuarios registrados para el panel de administración."""

    items: list[UserPublicResponse]
    count: int


class CreateUserRequest(BaseModel):
    """Solicitud de alta de usuario desde el panel de administración."""

    model_config = ConfigDict(str_strip_whitespace=True)

    username: str = Field(..., min_length=2, max_length=64)
    password: str = Field(..., min_length=6, max_length=256)
    role: Literal["DRIVER", "PASSENGER", "ADMIN"] = "DRIVER"
    full_name: str = Field(default="", max_length=120)

    @field_validator("role", mode="before")
    @classmethod
    def normalize_role(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip().upper()
        return value


class MessageResponse(BaseModel):
    """Respuesta genérica con mensaje informativo."""

    message: str


class RidePreviewResponse(BaseModel):
    """Vista en tiempo real de una carrera activa."""

    model_config = ConfigDict(extra="allow")

    ride_id: str
    status: str
    start_time: str
    stopped_seconds: float
    moving_seconds: float
    total_duration_seconds: float
    stopped_cost: float
    moving_cost: float
    total_cost: float
    current_rate: float
    driver_username: str
    fare: FareResponse


class CurrentRideResponse(BaseModel):
    """Estado actual del taxímetro (activo o libre) junto con estado de cobro reciente."""

    active: bool
    ride: Optional[RidePreviewResponse] = None
    pending_payment_ride: Optional[RideResponse] = None
    last_finished_ride: Optional[RideResponse] = None


class RideStatusUpdateRequest(BaseModel):
    """Cambio de estado operativo durante una carrera activa."""

    status: Literal["STOPPED", "MOVING"]

    @field_validator("status", mode="before")
    @classmethod
    def normalize_status(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip().upper()
        return value


class RideResponse(BaseModel):
    """Representación completa de una carrera."""

    model_config = ConfigDict(extra="allow")

    ride_id: str
    fare: FareResponse
    status: str
    start_time: str
    end_time: Optional[str] = None
    stopped_seconds: float
    moving_seconds: float
    total_duration_seconds: float
    total_cost: float
    driver_username: str = "taxista"
    created_at: Optional[str] = None
    payment_status: str = "PENDING"
    payment_method: Optional[str] = None
    payment_reference: Optional[str] = None
    paid_at: Optional[str] = None
    tip_amount: float = 0.0


class PayRideRequest(BaseModel):
    """Solicitud de cobro mediante la pasarela sandbox TaxiTech Pay."""

    model_config = ConfigDict(str_strip_whitespace=True)

    method: Literal["CARD", "BIZUM", "CASH"]
    tip_amount: float = Field(default=0.0, ge=0, allow_inf_nan=False)
    card_number: Optional[str] = None
    card_holder: Optional[str] = None
    card_expiry: Optional[str] = None
    card_cvc: Optional[str] = None
    bizum_phone: Optional[str] = None
    amount_tendered: Optional[float] = Field(default=None, ge=0, allow_inf_nan=False)

    @field_validator("method", mode="before")
    @classmethod
    def normalize_method(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip().upper()
        return value


class PaymentTransactionResponse(BaseModel):
    """Representación serializada de una transacción de pago sandbox."""

    model_config = ConfigDict(extra="allow")

    transaction_id: str
    ride_id: str
    method: str
    status: str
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
    processed_at: str


class PayRideResponse(BaseModel):
    """Resultado de un cobro aprobado."""

    ride: RideResponse
    transaction: PaymentTransactionResponse


class RidePaymentsResponse(BaseModel):
    """Historial de transacciones de pago asociadas a una carrera."""

    ride_id: str
    items: list[PaymentTransactionResponse]


class DailySummaryResponse(BaseModel):
    """Resumen diario de recaudación y tiempos (cuadre de caja)."""

    model_config = ConfigDict(extra="allow")

    target_date: str
    total_rides: int
    total_revenue: float
    total_stopped_seconds: float
    total_moving_seconds: float
    total_duration_seconds: float
    average_fare: float


class HistoryResponse(BaseModel):
    """Listado paginado de carreras junto con el resumen diario."""

    items: list[RideResponse]
    count: int
    summary: DailySummaryResponse
