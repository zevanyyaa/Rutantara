"""Keamanan: hash password (argon2), JWT, hashing token."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta
from typing import Any

from jose import JWTError, jwt  # type: ignore[import-untyped]
from passlib.context import CryptContext

from app.config.settings import get_settings
from app.core.exceptions import AuthError

_settings = get_settings()

# passlib dengan skema argon2 (sesuai spesifikasi)
pwd_context = CryptContext(
    schemes=["argon2"],
    deprecated="auto",
    argon2__time_cost=_settings.argon2_time_cost,
    argon2__memory_cost=_settings.argon2_memory_cost,
    argon2__parallelism=_settings.argon2_parallelism,
)

TOKEN_TYPE_ACCESS = "access"
TOKEN_TYPE_REFRESH = "refresh"


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return pwd_context.verify(password, password_hash)
    except Exception:
        return False


def create_access_token(user_id: str, role: str, extra: dict | None = None) -> tuple[str, int]:
    """Kembalikan (token, expires_in_detik)."""
    expire_minutes = _settings.access_token_expire_minutes
    now = datetime.now(UTC)
    expire = now + timedelta(minutes=expire_minutes)
    payload: dict[str, Any] = {
        "sub": user_id,
        "role": role,
        "typ": TOKEN_TYPE_ACCESS,
        "iat": now,
        "exp": expire,
    }
    if extra:
        payload.update(extra)
    token = jwt.encode(payload, _settings.secret_key, algorithm=_settings.jwt_algorithm)
    return token, expire_minutes * 60


def create_refresh_token(user_id: str, jti: str) -> tuple[str, datetime]:
    expire = datetime.now(UTC) + timedelta(days=_settings.refresh_token_expire_days)
    payload = {
        "sub": user_id,
        "typ": TOKEN_TYPE_REFRESH,
        "jti": jti,
        "iat": datetime.now(UTC),
        "exp": expire,
    }
    token = jwt.encode(payload, _settings.secret_key, algorithm=_settings.jwt_algorithm)
    return token, expire


def decode_token(token: str, expected_type: str | None = None) -> dict:
    try:
        payload = jwt.decode(
            token, _settings.secret_key, algorithms=[_settings.jwt_algorithm]
        )
    except JWTError as exc:
        raise AuthError("Token tidak valid atau kedaluwarsa") from exc
    if expected_type and payload.get("typ") != expected_type:
        raise AuthError("Jenis token salah")
    return payload


def hash_token(token: str) -> str:
    """Hash token (refresh/email) sebelum disimpan."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def hash_api_key(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def validate_password_strength(password: str) -> None:
    from app.core.exceptions import ValidationErrorR

    if len(password) < _settings.password_min_length:
        raise ValidationErrorR(
            f"Password minimal {_settings.password_min_length} karakter"
        )
    if not any(c.isdigit() for c in password):
        raise ValidationErrorR("Password harus mengandung angka")
    if not any(c.isalpha() for c in password):
        raise ValidationErrorR("Password harus mengandung huruf")
