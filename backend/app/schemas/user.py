"""Skema pengguna, konsen, dan status."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: EmailStr
    nama: str
    role: str
    telepon: str | None = None
    alamat: str | None = None
    lat: float | None = None
    lon: float | None = None
    kontak_darurat_nama: str | None = None
    kontak_darurat_telepon: str | None = None
    email_terverifikasi: bool = False
    is_pesisir: bool = False


class UserMeUpdate(BaseModel):
    nama: str | None = Field(default=None, max_length=120)
    telepon: str | None = None
    alamat: str | None = None
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)


class KontakUpdate(BaseModel):
    kontak_darurat_nama: str | None = Field(default=None, max_length=120)
    kontak_darurat_telepon: str | None = Field(default=None, max_length=32)


class KonsenIn(BaseModel):
    jenis: str
    disetujui: bool
    versi_kebijakan: str = "1.0"


class KonsenOut(BaseModel):
    jenis: str
    disetujui: bool
    versi_kebijakan: str
    waktu_setuju: datetime | None = None


class PushSubscribeIn(BaseModel):
    endpoint: str
    keys: dict  # {p256dh, auth}
    user_agent: str | None = None


class PerangkatIn(BaseModel):
    nama: str | None = None
    platform: str | None = None
    push_enabled: bool = False


class StatusBencanaRingkas(BaseModel):
    bencana_id: str | None = None
    level: str = "biasa"
    judul: str | None = None
    magnitudo: float | None = None
    jarak_km: float | None = None
    pesan: str = "Aman"


class UserStatusOut(BaseModel):
    status: str
    status_bencana: StatusBencanaRingkas
    rute: dict | None = None
    pesisir: dict | None = None
