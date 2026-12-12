"""Skema laporan warga & check-in keluarga."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class LaporIn(BaseModel):
    jenis: str = "merasakan"
    intensitas: str | None = None
    lat: float | None = None
    lon: float | None = None
    wilayah: str | None = None
    deskripsi: str | None = None
    gempa_id: str | None = None


class LaporanOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str | None
    gempa_id: str | None
    jenis: str
    intensitas: str | None
    lat: float | None
    lon: float | None
    wilayah: str | None
    deskripsi: str | None
    status: str
    waktu_lapor: datetime


class CheckInIn(BaseModel):
    status: str = "aman"
    pesan: str | None = None
    lat: float | None = None
    lon: float | None = None


class CheckInOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    status: str
    pesan: str | None
    created_at: datetime
