"""Pembuatan ID & token acak."""

from __future__ import annotations

import secrets
import uuid
from datetime import UTC, datetime


def uuid4_str() -> str:
    return str(uuid.uuid4())


def random_token(nbytes: int = 32) -> str:
    return secrets.token_urlsafe(nbytes)


def short_id(length: int = 8) -> str:
    return secrets.token_hex(length // 2 + 1)[:length]


def request_id() -> str:
    return uuid.uuid4().hex


def is_expired(expires_at: datetime | None) -> bool:
    if expires_at is None:
        return True
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    return expires_at < datetime.now(UTC)
