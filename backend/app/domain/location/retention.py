"""Retensi data lokasi: hapus/anonimkan saat bencana selesai."""

from __future__ import annotations

from datetime import datetime, timedelta

from app.config.settings import get_settings


def retention_cutoff(now: datetime | None = None) -> datetime:
    s = get_settings()
    base = now or datetime.utcnow()
    return base - timedelta(hours=s.live_location_retention_hours)


def harus_dihapus(diperbarui_pada: datetime, now: datetime | None = None) -> bool:
    return diperbarui_pada < retention_cutoff(now)
