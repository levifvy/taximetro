"""SQLAlchemy 2.x ride repository supporting SQLite and PostgreSQL."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Optional

from sqlalchemy import DateTime, Float, String, create_engine, inspect, select, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from taxitech.core.enums import PaymentStatus, RideStatus
from taxitech.core.models import DailySummary, Fare, Ride
from taxitech.infrastructure.repositories.base import RideRepository, compute_daily_summary


class _RideBase(DeclarativeBase):
    """Declarative base for ride persistence tables."""


class RideRecord(_RideBase):
    """ORM model mapping taxi rides to SQL storage."""

    __tablename__ = "rides"

    ride_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    start_time: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    end_time: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    stopped_seconds: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    moving_seconds: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    total_cost: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    driver_username: Mapped[str] = mapped_column(String(64), nullable=False, default="taxista")
    stopped_rate: Mapped[float] = mapped_column(Float, nullable=False, default=0.02)
    moving_rate: Mapped[float] = mapped_column(Float, nullable=False, default=0.05)
    currency: Mapped[str] = mapped_column(String(10), nullable=False, default="EUR")
    speed_threshold_kmh: Mapped[float] = mapped_column(Float, nullable=False, default=20.0)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)
    payment_status: Mapped[str] = mapped_column(String(20), nullable=False, default=PaymentStatus.PENDING.value)
    payment_method: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    payment_reference: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    paid_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    tip_amount: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)


_RIDE_MIGRATION_COLUMNS: tuple[tuple[str, str], ...] = (
    ("payment_status", "VARCHAR(20) NOT NULL DEFAULT 'PENDING'"),
    ("payment_method", "VARCHAR(20)"),
    ("payment_reference", "VARCHAR(64)"),
    ("paid_at", "TIMESTAMP"),
    ("tip_amount", "FLOAT NOT NULL DEFAULT 0.0"),
)


def _ensure_ride_columns(engine: Engine) -> None:
    """Idempotently add payment columns to legacy rides tables without dropping data."""
    inspector = inspect(engine)
    if not inspector.has_table("rides"):
        return
    existing = {col["name"] for col in inspector.get_columns("rides")}
    missing = [(name, ddl) for name, ddl in _RIDE_MIGRATION_COLUMNS if name not in existing]
    if not missing:
        return
    with engine.begin() as conn:
        for col_name, col_ddl in missing:
            conn.execute(text(f"ALTER TABLE rides ADD COLUMN {col_name} {col_ddl}"))


def ensure_sqlite_parent_dir(db_url: str) -> None:
    """Create parent directory for file-backed SQLite URLs."""
    parsed = make_url(db_url)
    if parsed.get_backend_name() == "sqlite" and parsed.database and parsed.database != ":memory:":
        Path(parsed.database).parent.mkdir(parents=True, exist_ok=True)


def _create_db_engine(db_url: str) -> Engine:
    ensure_sqlite_parent_dir(db_url)
    parsed = make_url(db_url)
    connect_args = {"check_same_thread": False} if parsed.get_backend_name() == "sqlite" else {}
    return create_engine(db_url, future=True, pool_pre_ping=True, connect_args=connect_args)


def _to_domain(record: RideRecord) -> Ride:
    return Ride(
        ride_id=record.ride_id,
        fare=Fare(
            stopped_rate=record.stopped_rate,
            moving_rate=record.moving_rate,
            currency=record.currency,
            speed_threshold_kmh=record.speed_threshold_kmh,
        ),
        status=RideStatus(record.status),
        start_time=record.start_time,
        end_time=record.end_time,
        stopped_seconds=float(record.stopped_seconds),
        moving_seconds=float(record.moving_seconds),
        total_cost=float(record.total_cost),
        driver_username=record.driver_username,
        created_at=record.created_at,
        payment_status=PaymentStatus(record.payment_status or PaymentStatus.PENDING.value),
        payment_method=record.payment_method,
        payment_reference=record.payment_reference,
        paid_at=record.paid_at,
        tip_amount=float(record.tip_amount or 0.0),
    )


def _to_record(ride: Ride) -> RideRecord:
    return RideRecord(
        ride_id=ride.ride_id,
        status=ride.status.value if isinstance(ride.status, RideStatus) else str(ride.status),
        start_time=ride.start_time,
        end_time=ride.end_time,
        stopped_seconds=float(ride.stopped_seconds),
        moving_seconds=float(ride.moving_seconds),
        total_cost=float(ride.total_cost),
        driver_username=ride.driver_username,
        stopped_rate=float(ride.fare.stopped_rate),
        moving_rate=float(ride.fare.moving_rate),
        currency=ride.fare.currency,
        speed_threshold_kmh=float(ride.fare.speed_threshold_kmh),
        created_at=ride.created_at,
        payment_status=(
            ride.payment_status.value
            if isinstance(ride.payment_status, PaymentStatus)
            else str(ride.payment_status)
        ),
        payment_method=ride.payment_method,
        payment_reference=ride.payment_reference,
        paid_at=ride.paid_at,
        tip_amount=float(ride.tip_amount or 0.0),
    )


class SQLRideRepository(RideRepository):
    """SQLAlchemy 2.x repository compatible with SQLite and PostgreSQL."""

    def __init__(
        self,
        db_url: str = "sqlite:///data/taxitech.db",
        engine: Optional[Engine] = None,
    ) -> None:
        self.db_url = db_url
        self.engine = engine if engine is not None else _create_db_engine(db_url)
        _RideBase.metadata.create_all(self.engine)
        _ensure_ride_columns(self.engine)

    def save(self, ride: Ride) -> None:
        with Session(self.engine) as session:
            session.merge(_to_record(ride))
            session.commit()

    def get_by_id(self, ride_id: str) -> Optional[Ride]:
        with Session(self.engine) as session:
            record = session.get(RideRecord, ride_id)
            return _to_domain(record) if record is not None else None

    def list_all(
        self,
        target_date: Optional[date] = None,
        only_finished: bool = False,
        limit: Optional[int] = None,
        offset: int = 0,
    ) -> list[Ride]:
        stmt = select(RideRecord)
        if only_finished:
            stmt = stmt.where(RideRecord.status == RideStatus.FINISHED.value)
        if target_date is not None:
            start_dt = datetime.combine(target_date, time.min)
            end_dt = start_dt + timedelta(days=1)
            stmt = stmt.where(RideRecord.start_time >= start_dt, RideRecord.start_time < end_dt)

        stmt = stmt.order_by(RideRecord.start_time.desc())
        if offset > 0:
            stmt = stmt.offset(offset)
        if limit is not None:
            stmt = stmt.limit(max(0, limit))

        with Session(self.engine) as session:
            records = session.scalars(stmt).all()
            return [_to_domain(record) for record in records]

    def get_daily_summary(self, target_date: Optional[date] = None) -> DailySummary:
        effective_date = target_date or date.today()
        rides = self.list_all(target_date=effective_date, only_finished=True)
        return compute_daily_summary(rides, effective_date)

    def close(self) -> None:
        self.engine.dispose()
