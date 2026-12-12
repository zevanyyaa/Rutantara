"""Skema alert."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class AlertIn(BaseModel):
    bencana_id: str | None = None
    level: str = "waspada"
    judul: str
    isi: str
    kanal: str = "push,email"
    target: dict | None = None
    terjadwal_pada: datetime | None = None


class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    bencana_id: str | None
    level: str
    judul: str
    isi: str
    kanal: str
    status: str
    jumlah_penerima: int
    terjadwal_pada: datetime | None = None
    terkirim_pada: datetime | None = None
    ditarik_pada: datetime | None = None


class EstimasiPenerimaOut(BaseModel):
    total: int
    pesisir: int
    per_kanal: dict[str, int]


class DeliveryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: str
    kanal: str
    status: str
    percobaan: int
    error: str | None = None
    terkirim_pada: datetime | None = None
