"""Sandbox payment gateway service (TaxiTech Pay) supporting Card, Bizum, and Cash."""

from __future__ import annotations

import copy
import math
import re
import secrets
import threading
import uuid
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Optional

from taxitech.core.enums import PaymentMethod, PaymentStatus, RideStatus
from taxitech.core.exceptions import (
    PaymentDeclinedError,
    PaymentError,
    PaymentValidationError,
    RideAlreadyPaidError,
    RideNotFoundError,
)
from taxitech.core.models import PaymentTransaction, Ride
from taxitech.infrastructure.logger import get_logger
from taxitech.infrastructure.repositories.base import RideRepository
from taxitech.infrastructure.repositories.payment_repo import PaymentRepository

_TWO_DECIMALS = Decimal("0.01")
_EXPIRY_RE = re.compile(r"^\s*(0[1-9]|1[0-2])\s*/\s*(\d{2}|\d{4})\s*$")

_DECLINED_CARDS: dict[str, tuple[str, str]] = {
    "4000000000009995": (
        "INSUFFICIENT_FUNDS",
        "Fondos insuficientes en la tarjeta de prueba.",
    ),
    "4000000000000002": (
        "ISSUER_DECLINED",
        "Operación denegada por el banco emisor (sandbox).",
    ),
}

_DECLINED_BIZUM_PHONES: dict[str, tuple[str, str]] = {
    "600000000": (
        "BIZUM_REJECTED",
        "Pago Bizum rechazado por el titular o sin saldo disponible.",
    ),
}

TIP_PRESETS: list[float] = [0.0, 0.5, 1.0, 2.0]


def _quantize_money(value: Decimal) -> Decimal:
    return value.quantize(_TWO_DECIMALS, rounding=ROUND_HALF_UP)


def _validate_money_value(value: Any, field_name: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        raise PaymentValidationError(f"El campo '{field_name}' debe ser un importe numérico válido.")
    numeric = float(value)
    if not math.isfinite(numeric) or numeric < 0:
        raise PaymentValidationError(f"El campo '{field_name}' debe ser un número finito mayor o igual que 0.")
    return _quantize_money(Decimal(str(value)))


def _luhn_check(digits: str) -> bool:
    total = 0
    reverse_digits = digits[::-1]
    for idx, ch in enumerate(reverse_digits):
        num = ord(ch) - 48
        if idx % 2 == 1:
            num *= 2
            if num > 9:
                num -= 9
        total += num
    return total % 10 == 0


def _detect_card_brand(digits: str) -> str:
    if digits.startswith("4"):
        return "VISA"
    if len(digits) >= 2 and digits[:2] in {"51", "52", "53", "54", "55"}:
        return "MASTERCARD"
    if len(digits) >= 4 and 2221 <= int(digits[:4]) <= 2720:
        return "MASTERCARD"
    if len(digits) >= 2 and digits[:2] in {"34", "37"}:
        return "AMEX"
    if digits.startswith("6011") or digits.startswith("65"):
        return "DISCOVER"
    return "CARD"


def _parse_and_validate_expiry(expiry: Optional[str], today: Optional[date] = None) -> tuple[int, int]:
    if not isinstance(expiry, str) or not expiry.strip():
        raise PaymentValidationError("La fecha de caducidad de la tarjeta es obligatoria (MM/AA).")
    match = _EXPIRY_RE.match(expiry)
    if match is None:
        raise PaymentValidationError("Formato de caducidad inválido. Use MM/AA o MM/AAAA.")
    month = int(match.group(1))
    year_raw = match.group(2)
    year = int(year_raw) + 2000 if len(year_raw) == 2 else int(year_raw)
    ref = today or date.today()
    if (year, month) < (ref.year, ref.month):
        raise PaymentValidationError("La tarjeta indicada está caducada.")
    return month, year


def _normalize_bizum_phone(phone: Optional[str]) -> str:
    if not isinstance(phone, str) or not phone.strip():
        raise PaymentValidationError("El teléfono Bizum es obligatorio.")
    cleaned = re.sub(r"[\s\-]", "", phone.strip())
    if cleaned.startswith("+34"):
        cleaned = cleaned[3:]
    elif cleaned.startswith("0034"):
        cleaned = cleaned[4:]
    if not re.fullmatch(r"[67]\d{8}", cleaned):
        raise PaymentValidationError(
            "Teléfono Bizum inválido. Debe tener 9 dígitos españoles y empezar por 6 o 7."
        )
    return cleaned


class PaymentService:
    """Thread-safe sandbox payment processor (never stores or logs raw PAN or CVC)."""

    def __init__(
        self,
        ride_repository: RideRepository,
        payment_repository: PaymentRepository,
    ) -> None:
        self.ride_repository = ride_repository
        self.payment_repository = payment_repository
        self._lock = threading.RLock()
        self._logger = get_logger("taxitech.payment")

    def get_sandbox_info(self) -> dict[str, Any]:
        """Return sandbox payment catalog, test cards, Bizum numbers, and tip presets."""
        return {
            "is_sandbox": True,
            "provider": "TaxiTech Pay Sandbox",
            "methods": [m.value for m in PaymentMethod],
            "tip_presets": list(TIP_PRESETS),
            "test_cards": [
                {
                    "label": "Visa Aprobada",
                    "brand": "VISA",
                    "number": "4242 4242 4242 4242",
                    "last4": "4242",
                    "expected": "APPROVED",
                    "description": "Autorización inmediata simulada.",
                },
                {
                    "label": "Mastercard Aprobada",
                    "brand": "MASTERCARD",
                    "number": "5555 5555 5555 4444",
                    "last4": "4444",
                    "expected": "APPROVED",
                    "description": "Autorización inmediata simulada.",
                },
                {
                    "label": "Visa Sin Fondos",
                    "brand": "VISA",
                    "number": "4000 0000 0000 9995",
                    "last4": "9995",
                    "expected": "DECLINED",
                    "code": "INSUFFICIENT_FUNDS",
                    "description": "Simula rechazo por saldo insuficiente (HTTP 402).",
                },
                {
                    "label": "Visa Denegada",
                    "brand": "VISA",
                    "number": "4000 0000 0000 0002",
                    "last4": "0002",
                    "expected": "DECLINED",
                    "code": "ISSUER_DECLINED",
                    "description": "Simula denegación del banco emisor (HTTP 402).",
                },
            ],
            "test_bizum": [
                {
                    "label": "Bizum Aprobado",
                    "phone": "612345678",
                    "expected": "APPROVED",
                    "description": "Confirmación instantánea simulada.",
                },
                {
                    "label": "Bizum Rechazado",
                    "phone": "600000000",
                    "expected": "DECLINED",
                    "code": "BIZUM_REJECTED",
                    "description": "Simula rechazo del titular en Bizum (HTTP 402).",
                },
            ],
        }

    def list_ride_payments(self, ride_id: str) -> list[PaymentTransaction]:
        """Return all payment attempts for a ride ordered newest first."""
        return self.payment_repository.list_by_ride_id(ride_id)

    def _new_tx_id(self) -> str:
        return f"TXP-{uuid.uuid4().hex[:8].upper()}"

    def _new_auth_code(self) -> str:
        return f"AUTH-{secrets.randbelow(900000) + 100000}"

    def process_payment(
        self,
        ride_id: str,
        method: PaymentMethod | str,
        tip_amount: float = 0.0,
        card_number: Optional[str] = None,
        card_holder: Optional[str] = None,
        card_expiry: Optional[str] = None,
        card_cvc: Optional[str] = None,
        bizum_phone: Optional[str] = None,
        amount_tendered: Optional[float] = None,
    ) -> tuple[Ride, PaymentTransaction]:
        """Validate and execute a sandbox payment for a finished ride."""
        try:
            resolved_method = (
                method if isinstance(method, PaymentMethod) else PaymentMethod(str(method).strip().upper())
            )
        except ValueError as exc:
            raise PaymentValidationError(
                f"Método de pago no soportado: {method!r}. Use CARD, BIZUM o CASH."
            ) from exc

        tip_dec = _validate_money_value(tip_amount, "tip_amount")

        with self._lock:
            ride = self.ride_repository.get_by_id(ride_id)
            if ride is None:
                raise RideNotFoundError(f"No se encontró la carrera '{ride_id}'.")

            if ride.status != RideStatus.FINISHED:
                raise PaymentError(
                    f"La carrera '{ride_id}' no está finalizada y no puede cobrarse todavía."
                )

            if ride.payment_status == PaymentStatus.PAID:
                raise RideAlreadyPaidError(
                    f"La carrera '{ride_id}' ya fue cobrada ({ride.payment_reference or 'PAGADA'})."
                )

            ride_amount_dec = _quantize_money(Decimal(str(max(0.0, float(ride.total_cost)))))
            total_dec = _quantize_money(ride_amount_dec + tip_dec)
            currency = ride.fare.currency

            card_brand: Optional[str] = None
            card_last4: Optional[str] = None
            clean_holder: Optional[str] = None
            bizum_masked: Optional[str] = None
            tendered_out: Optional[float] = None
            change_out: Optional[float] = None
            decline_info: Optional[tuple[str, str]] = None

            if resolved_method == PaymentMethod.CARD:
                if not isinstance(card_number, str) or not card_number.strip():
                    raise PaymentValidationError("El número de tarjeta es obligatorio.")
                digits = re.sub(r"[\s\-]", "", card_number)
                if not digits.isdigit() or not (13 <= len(digits) <= 19):
                    raise PaymentValidationError("El número de tarjeta debe contener entre 13 y 19 dígitos.")
                if not _luhn_check(digits):
                    raise PaymentValidationError("El número de tarjeta no supera la validación Luhn.")

                if not isinstance(card_holder, str) or not card_holder.strip():
                    raise PaymentValidationError("El nombre del titular de la tarjeta es obligatorio.")
                clean_holder = card_holder.strip()

                _parse_and_validate_expiry(card_expiry)

                cvc_clean = (card_cvc or "").strip() if isinstance(card_cvc, str) else ""
                if not re.fullmatch(r"\d{3,4}", cvc_clean):
                    raise PaymentValidationError("El código CVC debe tener 3 o 4 dígitos numéricos.")

                card_brand = _detect_card_brand(digits)
                card_last4 = digits[-4:]
                decline_info = _DECLINED_CARDS.get(digits)

            elif resolved_method == PaymentMethod.BIZUM:
                phone_digits = _normalize_bizum_phone(bizum_phone)
                bizum_masked = f"*** *** {phone_digits[-3:]}"
                decline_info = _DECLINED_BIZUM_PHONES.get(phone_digits)

            elif resolved_method == PaymentMethod.CASH:
                if amount_tendered is None:
                    tendered_dec = total_dec
                else:
                    tendered_dec = _validate_money_value(amount_tendered, "amount_tendered")
                if tendered_dec < total_dec:
                    raise PaymentValidationError(
                        f"El importe entregado ({tendered_dec:.2f} {currency}) es inferior al total "
                        f"({total_dec:.2f} {currency})."
                    )
                tendered_out = float(tendered_dec)
                change_out = float(_quantize_money(tendered_dec - total_dec))

            now = datetime.now()
            tx_id = self._new_tx_id()

            if decline_info is not None:
                failure_code, failure_reason = decline_info
                failed_tx = PaymentTransaction(
                    transaction_id=tx_id,
                    ride_id=ride.ride_id,
                    method=resolved_method,
                    status=PaymentStatus.FAILED,
                    ride_amount=float(ride_amount_dec),
                    tip_amount=float(tip_dec),
                    total_charged=float(total_dec),
                    currency=currency,
                    card_brand=card_brand,
                    card_last4=card_last4,
                    cardholder_name=clean_holder,
                    bizum_phone_masked=bizum_masked,
                    failure_code=failure_code,
                    failure_reason=failure_reason,
                    is_sandbox=True,
                    processed_at=now,
                )
                self.payment_repository.save(failed_tx)
                ride.payment_status = PaymentStatus.FAILED
                self.ride_repository.save(ride)
                self._logger.warning(
                    "Pago rechazado (sandbox): tx=%s ride=%s method=%s code=%s total=%.2f %s",
                    tx_id,
                    ride.ride_id,
                    resolved_method.value,
                    failure_code,
                    float(total_dec),
                    currency,
                )
                raise PaymentDeclinedError(
                    failure_reason,
                    code=failure_code,
                    transaction=copy.deepcopy(failed_tx),
                )

            auth_code = self._new_auth_code()
            paid_tx = PaymentTransaction(
                transaction_id=tx_id,
                ride_id=ride.ride_id,
                method=resolved_method,
                status=PaymentStatus.PAID,
                ride_amount=float(ride_amount_dec),
                tip_amount=float(tip_dec),
                total_charged=float(total_dec),
                currency=currency,
                card_brand=card_brand,
                card_last4=card_last4,
                cardholder_name=clean_holder,
                bizum_phone_masked=bizum_masked,
                amount_tendered=tendered_out,
                change_due=change_out,
                authorization_code=auth_code,
                is_sandbox=True,
                processed_at=now,
            )
            self.payment_repository.save(paid_tx)

            ride.payment_status = PaymentStatus.PAID
            ride.payment_method = resolved_method.value
            ride.payment_reference = tx_id
            ride.paid_at = now
            ride.tip_amount = float(tip_dec)
            self.ride_repository.save(ride)

            self._logger.info(
                "Pago aprobado (sandbox): tx=%s auth=%s ride=%s method=%s total=%.2f %s (tip=%.2f)",
                tx_id,
                auth_code,
                ride.ride_id,
                resolved_method.value,
                float(total_dec),
                currency,
                float(tip_dec),
            )
            return copy.deepcopy(ride), copy.deepcopy(paid_tx)
