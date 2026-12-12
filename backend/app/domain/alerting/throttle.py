"""Throttle alert (in-memory + Redis bila tersedia)."""

from __future__ import annotations

import time

from app.config.settings import get_settings

_settings = get_settings()

# key -> timestamp terakhir
_last_sent: dict[str, float] = {}


def should_throttle(key: str, window_seconds: int | None = None) -> bool:
    """True jika alert untuk key ini masih dalam jendela throttle."""
    window = window_seconds if window_seconds is not None else _settings.alert_throttle_seconds
    now = time.time()
    last = _last_sent.get(key)
    if last is not None and (now - last) < window:
        return True
    _last_sent[key] = now
    return False


def reset_throttle(key: str | None = None) -> None:
    if key is None:
        _last_sent.clear()
    else:
        _last_sent.pop(key, None)
