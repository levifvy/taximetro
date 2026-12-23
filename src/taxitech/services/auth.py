"""Authentication, Argon2id password hashing, lockout, and HMAC token service."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time
from typing import Callable, Optional

try:
    from argon2 import PasswordHasher as Argon2PasswordHasher
    from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
except ImportError:
    Argon2PasswordHasher = None  # type: ignore[assignment,misc]
    InvalidHashError = VerificationError = VerifyMismatchError = Exception  # type: ignore[assignment,misc]

from taxitech.core.enums import UserRole
from taxitech.core.exceptions import AuthenticationError, UserAlreadyExistsError
from taxitech.core.models import User
from taxitech.infrastructure.logger import get_logger
from taxitech.infrastructure.repositories.user_repo import UserRepository

MIN_PASSWORD_LENGTH = 6
PBKDF2_FALLBACK_ITERATIONS = 600_000
_USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]+$")


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(encoded: str) -> bytes:
    padding = "=" * (-len(encoded) % 4)
    return base64.urlsafe_b64decode(encoded + padding)


class PasswordHasher:
    """Hashes passwords with Argon2id (PBKDF2-SHA256 fallback) and verifies both formats."""

    def __init__(self) -> None:
        self._argon2 = Argon2PasswordHasher() if Argon2PasswordHasher is not None else None

    def hash_password(self, password: str) -> str:
        """Hash a plaintext password using Argon2id, falling back to pbkdf2_sha256 if absent."""
        if not isinstance(password, str) or not password:
            raise ValueError("La contraseña no puede estar vacía.")
        if self._argon2 is not None:
            return self._argon2.hash(password)
        salt = secrets.token_hex(16)
        derived = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt.encode("utf-8"),
            PBKDF2_FALLBACK_ITERATIONS,
        ).hex()
        return f"pbkdf2_sha256${PBKDF2_FALLBACK_ITERATIONS}${salt}${derived}"

    def verify_password(self, password: str, stored_hash: str) -> bool:
        """Verify plaintext password against an Argon2id or pbkdf2_sha256 hash."""
        if not isinstance(password, str) or not isinstance(stored_hash, str) or not stored_hash:
            return False

        if stored_hash.startswith("$argon2"):
            if self._argon2 is None:
                return False
            try:
                return self._argon2.verify(stored_hash, password)
            except (VerifyMismatchError, InvalidHashError, VerificationError):
                return False

        if stored_hash.startswith("pbkdf2_sha256$"):
            return self._verify_pbkdf2(password, stored_hash)

        return False

    @staticmethod
    def _verify_pbkdf2(password: str, stored_hash: str) -> bool:
        parts = stored_hash.split("$")
        if len(parts) != 4:
            return False
        _, iterations_raw, salt, expected_hex = parts
        try:
            iterations = int(iterations_raw)
        except ValueError:
            return False
        if iterations <= 0 or not salt or not expected_hex:
            return False

        derived = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt.encode("utf-8"),
            iterations,
        ).hex()
        return hmac.compare_digest(derived, expected_hex.lower())


class AuthService:
    """Handles user seeding, lockout-protected login, signed tokens, and password changes."""

    def __init__(
        self,
        user_repository: UserRepository,
        secret_key: Optional[str] = None,
        max_failed_attempts: int = 5,
        lockout_seconds: float = 60.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.user_repository = user_repository
        resolved_secret = secret_key or os.getenv("TAXITECH_SECRET_KEY") or secrets.token_hex(32)
        self._secret_key = resolved_secret.encode("utf-8")
        self._max_failed_attempts = max(1, int(max_failed_attempts))
        self._lockout_seconds = max(0.0, float(lockout_seconds))
        self._clock = clock
        self._hasher = PasswordHasher()
        self._lock = threading.RLock()
        self._failed_attempts: dict[str, int] = {}
        self._locked_until: dict[str, float] = {}
        self._logger = get_logger("taxitech.auth")

    def ensure_default_users(self) -> None:
        """Seed default driver, passenger, and admin accounts if absent (hashes only)."""
        defaults = [
            (
                "taxista",
                os.getenv("TAXITECH_DEFAULT_PASSWORD") or "taxitech2025",
                UserRole.DRIVER,
                "Conductor TaxiTech",
            ),
            (
                "pasajero",
                os.getenv("TAXITECH_PASSENGER_PASSWORD") or "pasajero2025",
                UserRole.PASSENGER,
                "Pasajero Móvil TaxiTech",
            ),
            (
                "admin",
                os.getenv("TAXITECH_ADMIN_PASSWORD") or "admin2025",
                UserRole.ADMIN,
                "Administrador TaxiTech",
            ),
        ]
        for username, raw_password, role, full_name in defaults:
            if self.user_repository.get_by_username(username) is None:
                user = User(
                    username=username,
                    password_hash=self._hasher.hash_password(raw_password),
                    role=role,
                    full_name=full_name,
                )
                self.user_repository.save(user)
                self._logger.info("Usuario por defecto creado: %s (%s)", username, role.value)

    def list_users(self) -> list[User]:
        """Return all persisted user accounts ordered by username."""
        return self.user_repository.list_all()

    def create_user(
        self,
        username: str,
        password: str,
        role: UserRole | str = UserRole.DRIVER,
        full_name: str = "",
    ) -> User:
        """Validate, hash, and persist a new user account."""
        clean_username = (username or "").strip() if isinstance(username, str) else ""
        if len(clean_username) < 2 or _USERNAME_RE.fullmatch(clean_username) is None:
            raise ValueError(
                "Nombre de usuario inválido. Mínimo 2 caracteres (letras, números, '_', '.', '-')."
            )
        if not isinstance(password, str) or len(password) < MIN_PASSWORD_LENGTH:
            raise ValueError(
                f"La contraseña debe tener al menos {MIN_PASSWORD_LENGTH} caracteres."
            )
        try:
            resolved_role = (
                role if isinstance(role, UserRole) else UserRole(str(role).strip().upper())
            )
        except ValueError as exc:
            raise ValueError(
                f"Rol inválido: {role!r}. Use DRIVER, PASSENGER o ADMIN."
            ) from exc

        with self._lock:
            if self.user_repository.get_by_username(clean_username) is not None:
                raise UserAlreadyExistsError(f"El usuario '{clean_username}' ya existe.")

            clean_name = (full_name or "").strip() if isinstance(full_name, str) else ""
            user = User(
                username=clean_username,
                password_hash=self._hasher.hash_password(password),
                role=resolved_role,
                full_name=clean_name or clean_username,
            )
            self.user_repository.save(user)
            self._logger.info(
                "Nuevo usuario creado: %s (%s)",
                user.username,
                user.role.value,
            )
            return user

    def authenticate(self, username: str, password: str) -> User:
        """Authenticate a user by username and password with brute-force lockout protection."""
        clean_username = (username or "").strip()
        if not clean_username or not password:
            raise AuthenticationError("Usuario o contraseña inválidos.")

        with self._lock:
            now = self._clock()
            locked_until = self._locked_until.get(clean_username)
            if locked_until is not None:
                if now < locked_until:
                    remaining = max(1, int(locked_until - now))
                    self._logger.warning("Intento de acceso en cuenta bloqueada: %s", clean_username)
                    raise AuthenticationError(
                        f"Cuenta bloqueada temporalmente por demasiados intentos. Espere {remaining}s."
                    )
                del self._locked_until[clean_username]
                self._failed_attempts.pop(clean_username, None)

        user = self.user_repository.get_by_username(clean_username)
        if user is None or not self._hasher.verify_password(password, user.password_hash):
            with self._lock:
                attempts = self._failed_attempts.get(clean_username, 0) + 1
                self._failed_attempts[clean_username] = attempts
                if attempts >= self._max_failed_attempts:
                    self._locked_until[clean_username] = self._clock() + self._lockout_seconds
                    self._logger.warning(
                        "Cuenta bloqueada tras %d intentos fallidos: %s",
                        attempts,
                        clean_username,
                    )
                else:
                    self._logger.warning(
                        "Autenticación fallida (%d/%d) para: %s",
                        attempts,
                        self._max_failed_attempts,
                        clean_username,
                    )
            raise AuthenticationError("Credenciales inválidas.")

        with self._lock:
            self._failed_attempts.pop(clean_username, None)
            self._locked_until.pop(clean_username, None)

        self._logger.info("Inicio de sesión exitoso: %s (%s)", user.username, user.role.value)
        return user

    def create_token(self, user: User, ttl_seconds: int = 28800) -> str:
        """Issue an HMAC-SHA256 signed base64url token for an authenticated user."""
        now = int(time.time())
        payload = {
            "sub": user.username,
            "role": user.role.value if isinstance(user.role, UserRole) else str(user.role),
            "iat": now,
            "exp": now + int(ttl_seconds),
        }
        payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
        signature = hmac.new(
            self._secret_key,
            payload_b64.encode("ascii"),
            hashlib.sha256,
        ).digest()
        return f"{payload_b64}.{_b64url_encode(signature)}"

    def verify_token(self, token: str) -> User:
        """Verify an HMAC-SHA256 signed token and return the corresponding User."""
        if not isinstance(token, str) or "." not in token:
            raise AuthenticationError("Token de acceso malformado.")

        parts = token.strip().split(".")
        if len(parts) != 2 or not parts[0] or not parts[1]:
            raise AuthenticationError("Token de acceso malformado.")

        payload_b64, sig_b64 = parts
        expected_sig = hmac.new(
            self._secret_key,
            payload_b64.encode("ascii"),
            hashlib.sha256,
        ).digest()
        expected_sig_b64 = _b64url_encode(expected_sig)

        if not hmac.compare_digest(sig_b64, expected_sig_b64):
            raise AuthenticationError("Firma del token inválida.")

        try:
            payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
            if not isinstance(payload, dict):
                raise ValueError("Payload inválido")
            username = payload["sub"]
            exp = float(payload["exp"])
        except Exception as exc:
            raise AuthenticationError("Payload del token inválido.") from exc

        if time.time() >= exp:
            raise AuthenticationError("El token de acceso ha expirado.")

        user = self.user_repository.get_by_username(str(username))
        if user is None:
            raise AuthenticationError("Usuario asociado al token no encontrado.")
        return user

    def change_password(self, username: str, current_password: str, new_password: str) -> None:
        """Validate current password, enforce minimal strength, and persist a new Argon2id hash."""
        user = self.authenticate(username, current_password)
        if not isinstance(new_password, str) or len(new_password) < MIN_PASSWORD_LENGTH:
            raise AuthenticationError(
                f"La nueva contraseña debe tener al menos {MIN_PASSWORD_LENGTH} caracteres."
            )
        user.password_hash = self._hasher.hash_password(new_password)
        self.user_repository.save(user)
        self._logger.info("Contraseña actualizada para usuario: %s", user.username)
