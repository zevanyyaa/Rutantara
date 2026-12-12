"""Skema sumber status, batas wilayah, health."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class SumberStatusOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    nama: str
    status: str
    aktif: bool
    terakhir_sukses: datetime | None = None
    terakhir_error: datetime | None = None
    pesan_error: str | None = None
    jumlah_event_terakhir: int = 0
    latensi_ms: float | None = None


class HealthOut(BaseModel):
    status: str
    versi: str
    db: str
    redis: str
    sumber: list[SumberStatusOut] = []
