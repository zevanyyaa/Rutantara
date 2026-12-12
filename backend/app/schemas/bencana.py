"""Skema bencana."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class LevelHistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    level_lama: str | None
    level_baru: str
    alasan: str | None
    otomatis: bool
    created_at: datetime


class BencanaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    gempa_id: str | None
    level: str
    status: str
    judul: str
    deskripsi: str | None = None
    potensi_tsunami: bool = False
    wilayah: str | None = None
    lat: float | None = None
    lon: float | None = None
    magnitudo: float | None = None
    radius_terdampak_km: float = 100.0
    mulai_pada: datetime
    selesai_pada: datetime | None = None


class BencanaPatchIn(BaseModel):
    level: str | None = None
    radius_terdampak_km: float | None = None
    akhiri: bool = False
    alasan: str | None = None
