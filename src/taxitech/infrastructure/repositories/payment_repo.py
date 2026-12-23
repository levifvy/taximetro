"""Payment transaction repository interface with InMemory, JSON, and SQLAlchemy 2.x backends."""

from __future__ import annotations

import copy
import json
import threading
from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, Optional

from taxitech.core.enums import PaymentMethod, PaymentStatus
from taxitech.core.models import PaymentTransaction
from taxitech.infrastructure.repositories.file_repo import _atomic_write_text

if TYPE_CHECKING:
    from sqlalchemy.engine import Engine

_SQL_PAYMENT_COMPONENTS: Optional[tuple[Any, Any, Any, Any, Any]] = None
_SQL_COMPONENTS_LOCK = threading.RLock()


def _get_sql_payment_components() -> tuple[Any, Any, Any, Any, Any]:
    """Lazily import SQLAlchemy and build PaymentTransactionRecord ORM metadata."""
    global _SQL_PAYMENT_COMPONENTS
    if _SQL_PAYMENT_COMPONENTS is not None:
        return _SQL_PAYMENT_COMPONENTS

    with _SQL_COMPONENTS_LOCK:
        if _SQL_PAYMENT_COMPONENTS is not None:
            return _SQL_PAYMENT_COMPONENTS
        try:
            from sqlalchemy import Boolean, DateTime, Float, String, select
            from sqlalchemy.orm import DeclarativeBase, Session, mapped_column
        except ImportError as exc:
            raise RuntimeError(
                "SQLAlchemy no está instalado. Instale las dependencias "
                "('pip install SQLAlchemy') o use almacenamiento 'file' o 'memory'."
            ) from exc

        from taxitech.infrastructure.repositories.db_repo import _create_db_engine

        class _PaymentBase(DeclarativeBase):
            """Declarative base for payment transaction persistence tables."""

        class PaymentTransactionRecord(_PaymentBase):
            """ORM model storing sandbox payment attempts and approvals (masked data only)."""

            __tablename__ = "payment_transactions"

            transaction_id = mapped_column(String(64), primary_key=True)
            ride_id = mapped_column(String(64), nullable=False, index=True)
            method = mapped_column(String(20), nullable=False)
            status = mapped_column(String(20), nullable=False, index=True)
            ride_amount = mapped_column(Float, nullable=False, default=0.0)
            tip_amount = mapped_column(Float, nullable=False, default=0.0)
            total_charged = mapped_column(Float, nullable=False, default=0.0)
            currency = mapped_column(String(10), nullable=False, default="EUR")
            card_brand = mapped_column(String(32), nullable=True)
            card_last4 = mapped_column(String(4), nullable=True)
            cardholder_name = mapped_column(String(120), nullable=True)
            bizum_phone_masked = mapped_column(String(32), nullable=True)
            amount_tendered = mapped_column(Float, nullable=True)
            change_due = mapped_column(Float, nullable=True)
            authorization_code = mapped_column(String(64), nullable=True)
            failure_code = mapped_column(String(64), nullable=True)
            failure_reason = mapped_column(String(255), nullable=True)
            is_sandbox = mapped_column(Boolean, nullable=False, default=True)
            processed_at = mapped_column(DateTime, nullable=False, default=datetime.now, index=True)

        _SQL_PAYMENT_COMPONENTS = (
            Session,
            select,
            _PaymentBase,
            PaymentTransactionRecord,
            _create_db_engine,
        )
        return _SQL_PAYMENT_COMPONENTS


def __getattr__(name: str) -> Any:
    if name == "PaymentTransactionRecord":
        return _get_sql_payment_components()[3]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


class PaymentRepository(ABC):
    """Contract for payment transaction persistence backends."""

    @abstractmethod
    def save(self, transaction: PaymentTransaction) -> None:
        """Persist or update a payment transaction."""

    @abstractmethod
    def list_by_ride_id(self, ride_id: str) -> list[PaymentTransaction]:
        """List all payment transactions for a ride ordered newest first."""

    @abstractmethod
    def get_by_id(self, transaction_id: str) -> Optional[PaymentTransaction]:
        """Fetch a payment transaction by its unique identifier."""

    def close(self) -> None:
        """Release underlying storage resources (no-op by default)."""


class InMemoryPaymentRepository(PaymentRepository):
    """Thread-safe in-memory payment repository."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._transactions: dict[str, PaymentTransaction] = {}

    def save(self, transaction: PaymentTransaction) -> None:
        with self._lock:
            self._transactions[transaction.transaction_id] = copy.deepcopy(transaction)

    def list_by_ride_id(self, ride_id: str) -> list[PaymentTransaction]:
        with self._lock:
            items = [tx for tx in self._transactions.values() if tx.ride_id == ride_id]
            items.sort(key=lambda tx: tx.processed_at, reverse=True)
            return [copy.deepcopy(tx) for tx in items]

    def get_by_id(self, transaction_id: str) -> Optional[PaymentTransaction]:
        with self._lock:
            tx = self._transactions.get(transaction_id)
            return copy.deepcopy(tx) if tx is not None else None


class FilePaymentRepository(PaymentRepository):
    """Atomic JSON file repository for payment transactions."""

    def __init__(self, json_path: Path | str = "data/payments_history.json") -> None:
        self.json_path = Path(json_path)
        self._lock = threading.RLock()
        if not self.json_path.exists():
            _atomic_write_text(self.json_path, "[]\n")

    def _load_all_unlocked(self) -> list[PaymentTransaction]:
        if not self.json_path.exists():
            return []
        raw_text = self.json_path.read_text(encoding="utf-8").strip()
        if not raw_text:
            return []
        data = json.loads(raw_text)
        if not isinstance(data, list):
            raise ValueError(f"Se esperaba una lista JSON en {self.json_path}")
        return [PaymentTransaction.from_dict(item) for item in data]

    def _persist_unlocked(self, items: list[PaymentTransaction]) -> None:
        items_sorted = sorted(items, key=lambda tx: tx.processed_at, reverse=True)
        payload = json.dumps([tx.to_dict() for tx in items_sorted], indent=2, ensure_ascii=False) + "\n"
        _atomic_write_text(self.json_path, payload)

    def save(self, transaction: PaymentTransaction) -> None:
        with self._lock:
            items = self._load_all_unlocked()
            snapshot = PaymentTransaction.from_dict(transaction.to_dict())
            updated = False
            for idx, existing in enumerate(items):
                if existing.transaction_id == snapshot.transaction_id:
                    items[idx] = snapshot
                    updated = True
                    break
            if not updated:
                items.append(snapshot)
            self._persist_unlocked(items)

    def list_by_ride_id(self, ride_id: str) -> list[PaymentTransaction]:
        with self._lock:
            items = [tx for tx in self._load_all_unlocked() if tx.ride_id == ride_id]
            items.sort(key=lambda tx: tx.processed_at, reverse=True)
            return items

    def get_by_id(self, transaction_id: str) -> Optional[PaymentTransaction]:
        with self._lock:
            for tx in self._load_all_unlocked():
                if tx.transaction_id == transaction_id:
                    return tx
            return None


def _record_to_domain(record: Any) -> PaymentTransaction:
    return PaymentTransaction(
        transaction_id=record.transaction_id,
        ride_id=record.ride_id,
        method=PaymentMethod(record.method),
        status=PaymentStatus(record.status),
        ride_amount=float(record.ride_amount),
        tip_amount=float(record.tip_amount or 0.0),
        total_charged=float(record.total_charged),
        currency=record.currency,
        card_brand=record.card_brand,
        card_last4=record.card_last4,
        cardholder_name=record.cardholder_name,
        bizum_phone_masked=record.bizum_phone_masked,
        amount_tendered=float(record.amount_tendered) if record.amount_tendered is not None else None,
        change_due=float(record.change_due) if record.change_due is not None else None,
        authorization_code=record.authorization_code,
        failure_code=record.failure_code,
        failure_reason=record.failure_reason,
        is_sandbox=bool(record.is_sandbox),
        processed_at=record.processed_at,
    )


class SQLPaymentRepository(PaymentRepository):
    """SQLAlchemy 2.x repository for payment transactions (lazy SQLAlchemy import)."""

    def __init__(
        self,
        db_url: str = "sqlite:///data/taxitech.db",
        engine: Optional[Engine] = None,
    ) -> None:
        _, _, payment_base, _, create_db_engine = _get_sql_payment_components()
        self.db_url = db_url
        self.engine = engine if engine is not None else create_db_engine(db_url)
        payment_base.metadata.create_all(self.engine)

    def save(self, transaction: PaymentTransaction) -> None:
        session_cls, _, _, record_cls, _ = _get_sql_payment_components()
        record = record_cls(
            transaction_id=transaction.transaction_id,
            ride_id=transaction.ride_id,
            method=transaction.method.value if isinstance(transaction.method, PaymentMethod) else str(transaction.method),
            status=transaction.status.value if isinstance(transaction.status, PaymentStatus) else str(transaction.status),
            ride_amount=float(transaction.ride_amount),
            tip_amount=float(transaction.tip_amount),
            total_charged=float(transaction.total_charged),
            currency=transaction.currency,
            card_brand=transaction.card_brand,
            card_last4=transaction.card_last4,
            cardholder_name=transaction.cardholder_name,
            bizum_phone_masked=transaction.bizum_phone_masked,
            amount_tendered=float(transaction.amount_tendered) if transaction.amount_tendered is not None else None,
            change_due=float(transaction.change_due) if transaction.change_due is not None else None,
            authorization_code=transaction.authorization_code,
            failure_code=transaction.failure_code,
            failure_reason=transaction.failure_reason,
            is_sandbox=bool(transaction.is_sandbox),
            processed_at=transaction.processed_at,
        )
        with session_cls(self.engine) as session:
            session.merge(record)
            session.commit()

    def list_by_ride_id(self, ride_id: str) -> list[PaymentTransaction]:
        session_cls, select_fn, _, record_cls, _ = _get_sql_payment_components()
        stmt = (
            select_fn(record_cls)
            .where(record_cls.ride_id == ride_id)
            .order_by(record_cls.processed_at.desc())
        )
        with session_cls(self.engine) as session:
            records = session.scalars(stmt).all()
            return [_record_to_domain(r) for r in records]

    def get_by_id(self, transaction_id: str) -> Optional[PaymentTransaction]:
        session_cls, _, _, record_cls, _ = _get_sql_payment_components()
        with session_cls(self.engine) as session:
            record = session.get(record_cls, transaction_id)
            return _record_to_domain(record) if record is not None else None

    def close(self) -> None:
        self.engine.dispose()
