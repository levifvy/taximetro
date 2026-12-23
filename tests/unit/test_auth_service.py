"""Unit tests for PasswordHasher (Argon2id/PBKDF2) and AuthService security."""

from __future__ import annotations

import hashlib

import pytest

from taxitech.core.enums import UserRole
from taxitech.core.exceptions import AuthenticationError, UserAlreadyExistsError
from taxitech.infrastructure.repositories.user_repo import JsonUserRepository
from taxitech.services.auth import AuthService, PasswordHasher
from tests.conftest import FakeClock


class TestPasswordHasher:
    """Verify Argon2id hashing, random salting, and PBKDF2 fallback."""

    def test_argon2id_hash_and_verify(self) -> None:
        hasher = PasswordHasher()
        h1 = hasher.hash_password("taxitech2025")
        h2 = hasher.hash_password("taxitech2025")

        assert h1.startswith("$argon2id$")
        assert h2.startswith("$argon2id$")
        assert h1 != h2  # unique random salt per hash
        assert "taxitech2025" not in h1
        assert hasher.verify_password("taxitech2025", h1) is True
        assert hasher.verify_password("wrong-password", h1) is False

    def test_pbkdf2_sha256_fallback_verification(self) -> None:
        hasher = PasswordHasher()
        password = "legacy-secret-password"
        salt = "taxitech-legacy-salt"
        iterations = 100_000
        digest_hex = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt.encode("utf-8"),
            iterations,
        ).hex()
        encoded = f"pbkdf2_sha256${iterations}${salt}${digest_hex}"

        assert hasher.verify_password(password, encoded) is True
        assert hasher.verify_password("incorrect", encoded) is False
        assert hasher.verify_password(password, "pbkdf2_sha256$bad$format") is False


class TestAuthService:
    """Verify user seeding, authentication, HMAC tokens, password change, and lockout."""

    def test_default_users_seeded_without_plaintext_passwords(
        self, auth_service: AuthService
    ) -> None:
        users = {u.username: u for u in auth_service.user_repository.list_all()}
        assert "taxista" in users
        assert "pasajero" in users
        assert "admin" in users
        assert users["taxista"].role == UserRole.DRIVER
        assert users["pasajero"].role == UserRole.PASSENGER
        assert users["admin"].role == UserRole.ADMIN

        for user in users.values():
            assert user.password_hash.startswith("$argon2id$")
            assert "taxitech2025" not in user.password_hash
            assert "pasajero2025" not in user.password_hash
            assert "admin2025" not in user.password_hash

    def test_list_and_create_users_with_validation_and_duplicates(
        self, auth_service: AuthService
    ) -> None:
        initial_users = auth_service.list_users()
        assert {u.username for u in initial_users} == {"taxista", "pasajero", "admin"}

        passenger = auth_service.create_user(
            username="lucia.movil",
            password="LuciaPassword123",
            role=UserRole.PASSENGER,
            full_name="Lucía Pasajera",
        )
        assert passenger.username == "lucia.movil"
        assert passenger.role == UserRole.PASSENGER
        assert passenger.full_name == "Lucía Pasajera"
        assert passenger.password_hash.startswith("$argon2id$")
        assert "LuciaPassword123" not in passenger.password_hash

        # Created user can authenticate and appears in list_users()
        authed = auth_service.authenticate("lucia.movil", "LuciaPassword123")
        assert authed.role == UserRole.PASSENGER
        assert "lucia.movil" in {u.username for u in auth_service.list_users()}

        # Duplicate username rejected
        with pytest.raises(UserAlreadyExistsError):
            auth_service.create_user(
                username="lucia.movil",
                password="OtherPassword123",
                role=UserRole.DRIVER,
            )

        # Invalid username, short password, and invalid role rejected
        with pytest.raises(ValueError):
            auth_service.create_user("a", "ValidPass123", UserRole.DRIVER)
        with pytest.raises(ValueError):
            auth_service.create_user("bad user!", "ValidPass123", UserRole.DRIVER)
        with pytest.raises(ValueError):
            auth_service.create_user("valid_user", "123", UserRole.DRIVER)
        with pytest.raises(ValueError):
            auth_service.create_user("valid_user", "ValidPass123", "SUPERUSER")

    def test_authenticate_success_and_failure(self, auth_service: AuthService) -> None:
        driver = auth_service.authenticate("taxista", "taxitech2025")
        assert driver.username == "taxista"
        assert driver.role == UserRole.DRIVER

        passenger = auth_service.authenticate("pasajero", "pasajero2025")
        assert passenger.username == "pasajero"
        assert passenger.role == UserRole.PASSENGER

        admin = auth_service.authenticate("admin", "admin2025")
        assert admin.username == "admin"
        assert admin.role == UserRole.ADMIN

        with pytest.raises(AuthenticationError):
            auth_service.authenticate("taxista", "wrong-pass")
        with pytest.raises(AuthenticationError):
            auth_service.authenticate("unknown", "taxitech2025")

    def test_token_create_verify_tamper_and_unknown_user(
        self, auth_service: AuthService, tmp_path
    ) -> None:
        user = auth_service.authenticate("taxista", "taxitech2025")
        token = auth_service.create_token(user, ttl_seconds=3600)
        assert isinstance(token, str) and "." in token

        verified = auth_service.verify_token(token)
        assert verified.username == "taxista"
        assert verified.role == UserRole.DRIVER

        # Tampering signature or payload must fail
        payload_part, sig_part = token.split(".", 1)
        tampered_sig = sig_part[:-1] + ("A" if sig_part[-1] != "A" else "B")
        with pytest.raises(AuthenticationError):
            auth_service.verify_token(f"{payload_part}.{tampered_sig}")
        with pytest.raises(AuthenticationError):
            auth_service.verify_token("not-a-valid-token")

        # Expired token must fail
        expired = auth_service.create_token(user, ttl_seconds=-10)
        with pytest.raises(AuthenticationError):
            auth_service.verify_token(expired)

        # Validly signed token for an unknown user in a different repo must fail
        empty_repo = JsonUserRepository(tmp_path / "empty_users.json")
        other_service = AuthService(
            user_repository=empty_repo,
            secret_key="test-secret-key-taxitech-2025",
        )
        with pytest.raises(AuthenticationError):
            other_service.verify_token(token)

    def test_change_password_invalidates_old_password(
        self, auth_service: AuthService
    ) -> None:
        auth_service.change_password("taxista", "taxitech2025", "NuevaClaveSegura99!")
        with pytest.raises(AuthenticationError):
            auth_service.authenticate("taxista", "taxitech2025")

        user = auth_service.authenticate("taxista", "NuevaClaveSegura99!")
        assert user.username == "taxista"

        # Wrong current password or too-short new password rejected
        with pytest.raises(AuthenticationError):
            auth_service.change_password("taxista", "incorrecta", "OtraClave1234")
        with pytest.raises((AuthenticationError, ValueError)):
            auth_service.change_password("taxista", "NuevaClaveSegura99!", "")

    def test_brute_force_lockout_and_recovery_with_fake_clock(
        self, auth_service: AuthService, fake_clock: FakeClock
    ) -> None:
        # max_failed_attempts=3, lockout_seconds=60.0 in fixture
        for _ in range(3):
            with pytest.raises(AuthenticationError):
                auth_service.authenticate("taxista", "bad-password")

        # Even the correct password must fail while locked out
        with pytest.raises(AuthenticationError):
            auth_service.authenticate("taxista", "taxitech2025")

        # Still locked after 59s
        fake_clock.advance(59.0)
        with pytest.raises(AuthenticationError):
            auth_service.authenticate("taxista", "taxitech2025")

        # Unlocked once lockout duration has elapsed
        fake_clock.advance(2.0)
        user = auth_service.authenticate("taxista", "taxitech2025")
        assert user.username == "taxista"
