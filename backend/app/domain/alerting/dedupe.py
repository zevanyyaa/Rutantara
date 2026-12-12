"""Dedupe alert untuk mencegah pengiriman dobel."""

from __future__ import annotations

import hashlib
import time

from app.config.settings import get_settings

_settings = get_settings()

_seen: dict[str, float] = {}


def dedup_token(user_id: str, alert_key: str, kanal: str) -> str:
    raw = f"{user_id}:{alert_key}:{kanal}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:32]  # noqa: S324


def is_duplicate(token: str, window_seconds: int | None = None) -> bool:
    window = window_seconds if window_seconds is not None else _settings.alert_dedup_window_seconds
    now = time.time()
    last = _seen.get(token)
    if last is not None and (now - last) < window:
        return True
    _seen[token] = now
    return False


def reset() -> None:
    _seen.clear()
