"""Perhitungan TTL lokasi live."""

from __future__ import annotations

from datetime import datetime, timedelta

from app.config.settings import get_settings


def ttl_expiry(now: datetime | None = None) -> datetime:
    s = get_settings()
    base = now or datetime.utcnow()
    return base + timedelta(seconds=s.live_location_ttl_seconds)


def is_expired(diperbarui_pada: datetime, now: datetime | None = None) -> bool:
    s = get_settings()
    base = now or datetime.utcnow()
    return (base - diperbarui_pada) > timedelta(seconds=s.live_location_ttl_seconds)
