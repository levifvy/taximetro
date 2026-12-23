"""Unit & migration tests for TaxiTech Pay sandbox PaymentService and SQL auto-migration."""

from __future__ import annotations

import logging
import math
import sqlite3
from datetime import datetime
from pathlib import Path

import pytest

from taxitech.core.enums import PaymentMethod, PaymentStatus, RideStatus
from taxitech.core.exceptions import (
    PaymentDeclinedError,
    PaymentError,
    PaymentValidationError,
    RideAlreadyPaidError,
    RideNotFoundError,
)
from taxitech.core.models import Fare, Ride
from taxitech.infrastructure.logger import setup_logger
from taxitech.infrastructure.repositories.db_repo import SQLRideRepository
from taxitech.infrastructure.repositories.memory_repo import InMemoryRideRepository
from taxitech.infrastructure.repositories.payment_repo import (
    FilePaymentRepository,
    InMemoryPaymentRepository,
    SQLPaymentRepository,
)
from taxitech.services.payment import PaymentService
from tests.conftest import close_logger_handlers


def _create_finished_ride(
    repo: InMemoryRideRepository,
    ride_id: str = "TX-PAY-001",
    total_cost: float = 12.50,
    status: RideStatus = RideStatus.FINISHED,
) -> Ride:
    now = datetime.now().replace(microsecond=0)
    ride = Ride(
        ride_id=ride_id,
        fare=Fare(stopped_rate=0.02, moving_rate=0.05, currency="EUR"),
        status=status,
        start_time=now,
        end_time=now if status == RideStatus.FINISHED else None,
        stopped_seconds=25.0,
        moving_seconds=240.0,
        total_cost=total_cost,
        driver_username="taxista",
        created_at=now,
    )
    repo.save(ride)
    return ride


def _build_service() -> tuple[InMemoryRideRepository, InMemoryPaymentRepository, PaymentService]:
    ride_repo = InMemoryRideRepository()
    payment_repo = InMemoryPaymentRepository()
    return ride_repo, payment_repo, PaymentService(ride_repo, payment_repo)


class TestPaymentService:
    """Verify card/Bizum/cash sandbox payment flows, validations, and PCI masking."""

    def test_sandbox_info_catalog(self) -> None:
        _, _, service = _build_service()
        info = service.get_sandbox_info()
        assert info["is_sandbox"] is True
        assert set(info["methods"]) == {"CARD", "BIZUM", "CASH"}
        assert info["tip_presets"] == [0.0, 0.5, 1.0, 2.0]
        card_last4s = {c["last4"] for c in info["test_cards"]}
        assert {"4242", "4444", "9995", "0002"}.issubset(card_last4s)
        bizum_phones = {b["phone"] for b in info["test_bizum"]}
        assert {"612345678", "600000000"}.issubset(bizum_phones)

    def test_visa_and_mastercard_approvals_with_tips(self) -> None:
        ride_repo, _, service = _build_service()
        _create_finished_ride(ride_repo, "TX-VISA", total_cost=10.00)
        _create_finished_ride(ride_repo, "TX-MC", total_cost=15.35)

        ride1, tx1 = service.process_payment(
            ride_id="TX-VISA",
            method=PaymentMethod.CARD,
            tip_amount=1.50,
            card_number="4242 4242 4242 4242",
            card_holder="Ana Gómez",
            card_expiry="12/30",
            card_cvc="123",
        )
        assert ride1.payment_status == PaymentStatus.PAID
        assert ride1.payment_method == "CARD"
        assert ride1.payment_reference == tx1.transaction_id
        assert ride1.paid_at is not None
        assert ride1.tip_amount == 1.50
        assert tx1.status == PaymentStatus.PAID
        assert tx1.card_brand == "VISA"
        assert tx1.card_last4 == "4242"
        assert tx1.total_charged == 11.50
        assert tx1.authorization_code is not None and tx1.authorization_code.startswith("AUTH-")

        ride2, tx2 = service.process_payment(
            ride_id="TX-MC",
            method="CARD",
            tip_amount=0.0,
            card_number="5555-5555-5555-4444",
            card_holder="Luis Ruiz",
            card_expiry="01/2031",
            card_cvc="9876",
        )
        assert ride2.payment_status == PaymentStatus.PAID
        assert tx2.card_brand == "MASTERCARD"
        assert tx2.card_last4 == "4444"
        assert tx2.total_charged == 15.35

    @pytest.mark.parametrize(
        ("card_number", "expected_code"),
        [
            ("4000 0000 0000 9995", "INSUFFICIENT_FUNDS"),
            ("4000 0000 0000 0002", "ISSUER_DECLINED"),
        ],
    )
    def test_declined_cards_persist_failed_attempt_and_allow_retry(
        self, card_number: str, expected_code: str
    ) -> None:
        ride_repo, _, service = _build_service()
        _create_finished_ride(ride_repo, "TX-DECLINE", total_cost=8.00)

        with pytest.raises(PaymentDeclinedError) as exc_info:
            service.process_payment(
                ride_id="TX-DECLINE",
                method=PaymentMethod.CARD,
                card_number=card_number,
                card_holder="Carlos Test",
                card_expiry="12/30",
                card_cvc="321",
            )
        assert exc_info.value.code == expected_code
        assert exc_info.value.transaction is not None
        assert exc_info.value.transaction.status == PaymentStatus.FAILED

        after_fail = ride_repo.get_by_id("TX-DECLINE")
        assert after_fail is not None
        assert after_fail.payment_status == PaymentStatus.FAILED

        # Retry with approved card succeeds
        paid_ride, paid_tx = service.process_payment(
            ride_id="TX-DECLINE",
            method=PaymentMethod.CARD,
            card_number="4242 4242 4242 4242",
            card_holder="Carlos Test",
            card_expiry="12/30",
            card_cvc="321",
        )
        assert paid_ride.payment_status == PaymentStatus.PAID
        assert paid_tx.status == PaymentStatus.PAID

        attempts = service.list_ride_payments("TX-DECLINE")
        assert len(attempts) == 2
        assert {tx.status for tx in attempts} == {PaymentStatus.FAILED, PaymentStatus.PAID}

    @pytest.mark.parametrize(
        "kwargs",
        [
            {"card_number": "4242 4242 4242 4243", "card_holder": "Ana", "card_expiry": "12/30", "card_cvc": "123"},  # bad Luhn
            {"card_number": "424242", "card_holder": "Ana", "card_expiry": "12/30", "card_cvc": "123"},  # too short
            {"card_number": "4242 4242 4242 4242", "card_holder": "   ", "card_expiry": "12/30", "card_cvc": "123"},  # empty holder
            {"card_number": "4242 4242 4242 4242", "card_holder": "Ana", "card_expiry": "01/20", "card_cvc": "123"},  # expired
            {"card_number": "4242 4242 4242 4242", "card_holder": "Ana", "card_expiry": "13/30", "card_cvc": "123"},  # bad month
            {"card_number": "4242 4242 4242 4242", "card_holder": "Ana", "card_expiry": "12/30", "card_cvc": "12"},  # short CVC
            {"card_number": "4242 4242 4242 4242", "card_holder": "Ana", "card_expiry": "12/30", "card_cvc": "abc"},  # alpha CVC
        ],
    )
    def test_card_validation_errors(self, kwargs: dict[str, object]) -> None:
        ride_repo, _, service = _build_service()
        _create_finished_ride(ride_repo, "TX-BADCARD", total_cost=5.00)
        with pytest.raises(PaymentValidationError):
            service.process_payment(ride_id="TX-BADCARD", method=PaymentMethod.CARD, **kwargs)  # type: ignore[arg-type]

    def test_bizum_approval_decline_and_validation(self) -> None:
        ride_repo, _, service = _build_service()
        _create_finished_ride(ride_repo, "TX-BZ-OK", total_cost=9.00)
        _create_finished_ride(ride_repo, "TX-BZ-FAIL", total_cost=9.00)

        ride, tx = service.process_payment(
            ride_id="TX-BZ-OK",
            method=PaymentMethod.BIZUM,
            tip_amount=1.00,
            bizum_phone="+34 612 345 678",
        )
        assert ride.payment_status == PaymentStatus.PAID
        assert tx.bizum_phone_masked == "*** *** 678"
        assert "612345678" not in (tx.bizum_phone_masked or "")
        assert tx.total_charged == 10.00

        with pytest.raises(PaymentDeclinedError) as exc_info:
            service.process_payment(
                ride_id="TX-BZ-FAIL",
                method=PaymentMethod.BIZUM,
                bizum_phone="600000000",
            )
        assert exc_info.value.code == "BIZUM_REJECTED"

        with pytest.raises(PaymentValidationError):
            service.process_payment(
                ride_id="TX-BZ-FAIL",
                method=PaymentMethod.BIZUM,
                bizum_phone="512345678",
            )

    def test_cash_change_default_exact_and_underpayment(self) -> None:
        ride_repo, _, service = _build_service()
        _create_finished_ride(ride_repo, "TX-CASH-1", total_cost=12.30)
        _create_finished_ride(ride_repo, "TX-CASH-2", total_cost=7.50)

        ride, tx = service.process_payment(
            ride_id="TX-CASH-1",
            method=PaymentMethod.CASH,
            tip_amount=0.70,
            amount_tendered=20.00,
        )
        assert ride.payment_status == PaymentStatus.PAID
        assert tx.total_charged == 13.00
        assert tx.amount_tendered == 20.00
        assert tx.change_due == 7.00

        # Underpayment rejected
        with pytest.raises(PaymentValidationError):
            service.process_payment(
                ride_id="TX-CASH-2",
                method=PaymentMethod.CASH,
                amount_tendered=5.00,
            )

        # None amount_tendered defaults to exact total
        _, tx2 = service.process_payment(
            ride_id="TX-CASH-2",
            method=PaymentMethod.CASH,
            amount_tendered=None,
        )
        assert tx2.amount_tendered == 7.50
        assert tx2.change_due == 0.0

    def test_zero_euro_ride_with_tip_and_guards(self) -> None:
        ride_repo, _, service = _build_service()
        _create_finished_ride(ride_repo, "TX-ZERO", total_cost=0.0)
        _create_finished_ride(ride_repo, "TX-ACTIVE", total_cost=0.0, status=RideStatus.MOVING)

        # Zero fare + tip allowed
        ride, tx = service.process_payment(
            ride_id="TX-ZERO",
            method=PaymentMethod.CASH,
            tip_amount=2.00,
            amount_tendered=5.00,
        )
        assert ride.payment_status == PaymentStatus.PAID
        assert tx.ride_amount == 0.0
        assert tx.tip_amount == 2.00
        assert tx.total_charged == 2.00
        assert tx.change_due == 3.00

        # Double payment blocked
        with pytest.raises(RideAlreadyPaidError):
            service.process_payment(ride_id="TX-ZERO", method=PaymentMethod.CASH)

        # Unfinished ride blocked
        with pytest.raises(PaymentError):
            service.process_payment(ride_id="TX-ACTIVE", method=PaymentMethod.CASH)

        # Unknown ride blocked
        with pytest.raises(RideNotFoundError):
            service.process_payment(ride_id="TX-MISSING", method=PaymentMethod.CASH)

        # Invalid tip values rejected
        _create_finished_ride(ride_repo, "TX-TIPBAD", total_cost=5.0)
        for bad_tip in (-1.0, math.nan, math.inf, True):
            with pytest.raises(PaymentValidationError):
                service.process_payment(
                    ride_id="TX-TIPBAD",
                    method=PaymentMethod.CASH,
                    tip_amount=bad_tip,  # type: ignore[arg-type]
                )

    def test_pci_masking_no_raw_pan_or_cvc_in_storage_or_logs(self, tmp_path: Path) -> None:
        raw_pan_digits = "4242424242424242"
        raw_cvc = "847"
        log_dir = tmp_path / "logs"
        logger = setup_logger(
            log_dir=log_dir,
            log_file="pci_check.log",
            console_level=logging.CRITICAL,
            file_level=logging.INFO,
        )
        ride_repo = InMemoryRideRepository()
        json_path = tmp_path / "payments.json"
        file_pay_repo = FilePaymentRepository(json_path=json_path)
        db_file = tmp_path / "payments.db"
        sql_pay_repo = SQLPaymentRepository(db_url=f"sqlite:///{db_file.as_posix()}")

        try:
            _create_finished_ride(ride_repo, "TX-PCI-1", total_cost=14.00)
            svc_file = PaymentService(ride_repo, file_pay_repo)
            _, tx = svc_file.process_payment(
                ride_id="TX-PCI-1",
                method=PaymentMethod.CARD,
                card_number="4242 4242 4242 4242",
                card_holder="María PCI",
                card_expiry="12/30",
                card_cvc=raw_cvc,
            )
            sql_pay_repo.save(tx)
            for handler in logger.handlers:
                handler.flush()

            # Check JSON file contents
            json_text = json_path.read_text(encoding="utf-8")
            assert raw_pan_digits not in json_text
            assert "4242 4242 4242 4242" not in json_text
            assert raw_cvc not in json_text
            assert "4242" in json_text

            # Check log file contents
            log_text = (log_dir / "pci_check.log").read_text(encoding="utf-8")
            assert raw_pan_digits not in log_text
            assert "4242 4242 4242 4242" not in log_text
            assert raw_cvc not in log_text

            # Check SQLite serialized tx
            loaded = sql_pay_repo.get_by_id(tx.transaction_id)
            assert loaded is not None
            assert loaded.card_last4 == "4242"
            assert raw_pan_digits not in str(loaded.to_dict())
            assert raw_cvc not in str(loaded.to_dict())
        finally:
            close_logger_handlers(logger.name)
            file_pay_repo.close()
            sql_pay_repo.close()
            ride_repo.close()


class TestSQLiteAutoMigration:
    """Verify legacy rides tables migrate idempotently without losing existing rows."""

    def test_legacy_rides_table_migrates_payment_columns_safely(self, tmp_path: Path) -> None:
        db_file = tmp_path / "legacy_taxitech.db"
        conn = sqlite3.connect(db_file)
        try:
            conn.execute(
                """
                CREATE TABLE rides (
                    ride_id VARCHAR(64) PRIMARY KEY,
                    status VARCHAR(20) NOT NULL,
                    start_time DATETIME NOT NULL,
                    end_time DATETIME,
                    stopped_seconds FLOAT NOT NULL DEFAULT 0.0,
                    moving_seconds FLOAT NOT NULL DEFAULT 0.0,
                    total_cost FLOAT NOT NULL DEFAULT 0.0,
                    driver_username VARCHAR(64) NOT NULL DEFAULT 'taxista',
                    stopped_rate FLOAT NOT NULL DEFAULT 0.02,
                    moving_rate FLOAT NOT NULL DEFAULT 0.05,
                    currency VARCHAR(10) NOT NULL DEFAULT 'EUR',
                    speed_threshold_kmh FLOAT NOT NULL DEFAULT 20.0,
                    created_at DATETIME NOT NULL
                )
                """
            )
            conn.execute(
                """
                INSERT INTO rides (
                    ride_id, status, start_time, end_time,
                    stopped_seconds, moving_seconds, total_cost,
                    driver_username, stopped_rate, moving_rate,
                    currency, speed_threshold_kmh, created_at
                ) VALUES (
                    'TX-LEGACY-1', 'FINISHED', '2025-06-01 10:00:00', '2025-06-01 10:05:00',
                    60.0, 240.0, 13.20,
                    'taxista', 0.02, 0.05,
                    'EUR', 20.0, '2025-06-01 10:00:00'
                )
                """
            )
            conn.commit()
        finally:
            conn.close()

        db_url = f"sqlite:///{db_file.as_posix()}"
        repo1 = SQLRideRepository(db_url=db_url)
        try:
            legacy_ride = repo1.get_by_id("TX-LEGACY-1")
            assert legacy_ride is not None
            assert legacy_ride.total_cost == 13.20
            assert legacy_ride.payment_status == PaymentStatus.PENDING
            assert legacy_ride.payment_method is None
            assert legacy_ride.payment_reference is None
            assert legacy_ride.paid_at is None
            assert legacy_ride.tip_amount == 0.0
        finally:
            repo1.close()

        # Re-opening must be idempotent and keep the migrated row intact
        repo2 = SQLRideRepository(db_url=db_url)
        try:
            legacy_again = repo2.get_by_id("TX-LEGACY-1")
            assert legacy_again is not None
            assert legacy_again.total_cost == 13.20
            assert legacy_again.payment_status == PaymentStatus.PENDING
        finally:
            repo2.close()
