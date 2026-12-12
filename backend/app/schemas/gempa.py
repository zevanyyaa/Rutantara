"""Skema gempa."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class GempaBase(BaseModel):
    lat: float
    lon: float
    kedalaman_km: float | None = None
    magnitudo: float
    tipe_mag: str | None = None
    lokasi: str | None = None
    wilayah: str | None = None


class GempaOut(GempaBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    sumber: str
    sumber_event_id: str | None = None
    waktu_utc: datetime
    agensi: str | None = None
    potensi_tsunami: str | None = None
    dirasakan: str | None = None
    is_realtime: bool = False
    diperbarui_pada: datetime | None = None


class GempaDetail(GempaOut):
    meta: dict | None = None
    sumber_terkait: list[str] = Field(default_factory=list)


class GempaStatsItem(BaseModel):
    periode: str
    jumlah: int
    rata_magnitudo: float
    maks_magnitudo: float


class GempaStatsOut(BaseModel):
    group: str
    items: list[GempaStatsItem]
