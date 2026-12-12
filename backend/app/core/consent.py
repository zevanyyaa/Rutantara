"""Logika konsen (UU PDP)."""

from __future__ import annotations

from app.models.konsen import (
    KONSEN_ALERT_EMAIL,
    KONSEN_ALERT_PUSH,
    KONSEN_LOKASI,
    KONSEN_LOKASI_BENCANA,
)

REQUIRED_FOR_LIVE = {KONSEN_LOKASI, KONSEN_LOKASI_BENCANA}


def live_location_allowed(konsen_map: dict[str, bool]) -> bool:
    """Live location hanya boleh jika semua konsen wajib disetujui."""
    return all(konsen_map.get(k, False) for k in REQUIRED_FOR_LIVE)


def alert_channels_allowed(konsen_map: dict[str, bool]) -> list[str]:
    channels: list[str] = []
    if konsen_map.get(KONSEN_ALERT_PUSH):
        channels.append("push")
    if konsen_map.get(KONSEN_ALERT_EMAIL):
        channels.append("email")
    return channels
