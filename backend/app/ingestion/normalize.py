"""Normalisasi event mentah menjadi struktur seragam."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class NormalizedEvent:
    """Event ternormalisasi (belum masuk DB)."""

    sumber: str
    sumber_event_id: str | None
    waktu_utc: datetime
    lat: float
    lon: float
    kedalaman_km: float | None
    magnitudo: float
    tipe_mag: str | None
    agensi: str | None
    lokasi: str | None
    wilayah: str | None = None
    potensi_tsunami: str | None = None
    dirasakan: str | None = None
    is_realtime: bool = False
    meta: dict[str, Any] = field(default_factory=dict)

    def fingerprint_coords(self) -> tuple[float, float]:
        return (round(self.lat, 4), round(self.lon, 4))


@dataclass
class RawEvent:
    """Event mentah dari fetcher (sebelum normalisasi & geo-filter)."""

    sumber: str
    waktu_utc: datetime
    lat: float
    lon: float
    magnitudo: float
    kedalaman_km: float | None = None
    sumber_event_id: str | None = None
    tipe_mag: str | None = None
    agensi: str | None = None
    lokasi: str | None = None
    potensi_tsunami: str | None = None
    dirasakan: str | None = None
    meta: dict[str, Any] = field(default_factory=dict)


def normalize_event(
    raw: RawEvent,
    wilayah: str | None = None,
    is_realtime: bool = False,
) -> NormalizedEvent:
    """Konversi RawEvent -> NormalizedEvent."""
    return NormalizedEvent(
        sumber=raw.sumber,
        sumber_event_id=raw.sumber_event_id,
        waktu_utc=raw.waktu_utc,
        lat=raw.lat,
        lon=raw.lon,
        kedalaman_km=raw.kedalaman_km,
        magnitudo=raw.magnitudo,
        tipe_mag=raw.tipe_mag,
        agensi=raw.agensi,
        lokasi=raw.lokasi,
        wilayah=wilayah,
        potensi_tsunami=raw.potensi_tsunami,
        dirasakan=raw.dirasakan,
        is_realtime=is_realtime,
        meta=raw.meta,
    )
