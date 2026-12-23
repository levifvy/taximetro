"""User repository interface with JSON and SQLAlchemy 2.x backends."""

from __future__ import annotations

import copy
import json
import threading
from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, Optional

from taxitech.core.enums import UserRole
from taxitech.core.models import User
from taxitech.infrastructure.repositories.file_repo import _atomic_write_text

if TYPE_CHECKING:
    from sqlalchemy.engine import Engine

_SQL_USER_COMPONENTS: Optional[tuple[Any, Any, Any, Any, Any]] = None
_SQL_COMPONENTS_LOCK = threading.RLock()


def _get_sql_user_components() -> tuple[Any, Any, Any, Any, Any]:
    """Lazily import SQLAlchemy and build UserRecord ORM metadata."""
    global _SQL_USER_COMPONENTS
    if _SQL_USER_COMPONENTS is not None:
        return _SQL_USER_COMPONENTS

    with _SQL_COMPONENTS_LOCK:
        if _SQL_USER_COMPONENTS is not None:
            return _SQL_USER_COMPONENTS
        try:
            from sqlalchemy import DateTime, String, select
            from sqlalchemy.orm import DeclarativeBase, Session, mapped_column
        except ImportError as exc:
            raise RuntimeError(
                "SQLAlchemy no está instalado. Instale las dependencias "
                "('pip install SQLAlchemy') o use almacenamiento 'file' o 'memory'."
            ) from exc

        from taxitech.infrastructure.repositories.db_repo import _create_db_engine

        class _UserBase(DeclarativeBase):
            """Declarative base for user persistence tables."""

        class UserRecord(_UserBase):
            """ORM model storing operator credentials (hashes only) and roles."""

            __tablename__ = "users"

            username = mapped_column(String(64), primary_key=True)
            password_hash = mapped_column(String(256), nullable=False)
            role = mapped_column(String(20), nullable=False, default=UserRole.DRIVER.value)
            full_name = mapped_column(String(120), nullable=False, default="Conductor TaxiTech")
            created_at = mapped_column(DateTime, nullable=False, default=datetime.now)

        _SQL_USER_COMPONENTS = (Session, select, _UserBase, UserRecord, _create_db_engine)
        return _SQL_USER_COMPONENTS


def __getattr__(name: str) -> Any:
    if name == "UserRecord":
        return _get_sql_user_components()[3]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


class UserRepository(ABC):
    """Contract for operator/administrator account persistence."""

    @abstractmethod
    def save(self, user: User) -> None:
        """Create or update a user record."""

    @abstractmethod
    def get_by_username(self, username: str) -> Optional[User]:
        """Look up a user by unique username."""

    @abstractmethod
    def list_all(self) -> list[User]:
        """Return all stored users ordered by username."""

    def close(self) -> None:
        """Release underlying storage resources (no-op by default)."""


class JsonUserRepository(UserRepository):
    """Atomic JSON file repository for user accounts."""

    def __init__(self, users_path: Path | str = "data/users.json") -> None:
        self.users_path = Path(users_path)
        self._lock = threading.RLock()
        if not self.users_path.exists():
            _atomic_write_text(self.users_path, "[]\n")

    def _load_all_unlocked(self) -> list[User]:
        if not self.users_path.exists():
            return []
        raw_text = self.users_path.read_text(encoding="utf-8").strip()
        if not raw_text:
            return []
        data = json.loads(raw_text)
        if not isinstance(data, list):
            raise ValueError(f"Se esperaba una lista JSON en {self.users_path}")
        return [User.from_dict(item) for item in data]

    def _persist_unlocked(self, users: list[User]) -> None:
        users_sorted = sorted(users, key=lambda u: u.username)
        payload = json.dumps([u.to_dict() for u in users_sorted], indent=2, ensure_ascii=False) + "\n"
        _atomic_write_text(self.users_path, payload)

    def save(self, user: User) -> None:
        with self._lock:
            users = self._load_all_unlocked()
            snapshot = copy.deepcopy(user)
            updated = False
            for idx, existing in enumerate(users):
                if existing.username == snapshot.username:
                    users[idx] = snapshot
                    updated = True
                    break
            if not updated:
                users.append(snapshot)
            self._persist_unlocked(users)

    def get_by_username(self, username: str) -> Optional[User]:
        with self._lock:
            for user in self._load_all_unlocked():
                if user.username == username:
                    return copy.deepcopy(user)
            return None

    def list_all(self) -> list[User]:
        with self._lock:
            users = self._load_all_unlocked()
            users.sort(key=lambda u: u.username)
            return [copy.deepcopy(u) for u in users]


class SQLUserRepository(UserRepository):
    """SQLAlchemy 2.x repository for operator/administrator accounts."""

    def __init__(
        self,
        db_url: str = "sqlite:///data/taxitech.db",
        engine: Optional[Engine] = None,
    ) -> None:
        _, _, user_base, _, create_db_engine = _get_sql_user_components()
        self.db_url = db_url
        self.engine = engine if engine is not None else create_db_engine(db_url)
        user_base.metadata.create_all(self.engine)

    def save(self, user: User) -> None:
        session_cls, _, _, user_record_cls, _ = _get_sql_user_components()
        record = user_record_cls(
            username=user.username,
            password_hash=user.password_hash,
            role=user.role.value if isinstance(user.role, UserRole) else str(user.role),
            full_name=user.full_name,
            created_at=user.created_at,
        )
        with session_cls(self.engine) as session:
            session.merge(record)
            session.commit()

    def get_by_username(self, username: str) -> Optional[User]:
        session_cls, _, _, user_record_cls, _ = _get_sql_user_components()
        with session_cls(self.engine) as session:
            record = session.get(user_record_cls, username)
            if record is None:
                return None
            return User(
                username=record.username,
                password_hash=record.password_hash,
                role=UserRole(record.role),
                full_name=record.full_name,
                created_at=record.created_at,
            )

    def list_all(self) -> list[User]:
        session_cls, select_fn, _, user_record_cls, _ = _get_sql_user_components()
        stmt = select_fn(user_record_cls).order_by(user_record_cls.username.asc())
        with session_cls(self.engine) as session:
            records = session.scalars(stmt).all()
            return [
                User(
                    username=r.username,
                    password_hash=r.password_hash,
                    role=UserRole(r.role),
                    full_name=r.full_name,
                    created_at=r.created_at,
                )
                for r in records
            ]

    def close(self) -> None:
        self.engine.dispose()
