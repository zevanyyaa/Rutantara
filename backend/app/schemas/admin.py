"""Skema admin (pengguna, instansi, apikey, settings, audit)."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr


class UserAdminOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: EmailStr
    nama: str
    role: str
    telepon: str | None = None
    wilayah_tugas: str | None = None
    instansi_id: int | None = None
    is_aktif: bool
    is_pesisir: bool
    created_at: datetime | None = None


class UserAdminPatch(BaseModel):
    role: str | None = None
    is_aktif: bool | None = None
    wilayah_tugas: str | None = None
    instansi_id: int | None = None
    nama: str | None = None


class InstansiIn(BaseModel):
    nama: str
    jenis: str | None = None
    wilayah: str | None = None
    kontak: str | None = None
    alamat: str | None = None


class InstansiOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nama: str
    jenis: str | None
    wilayah: str | None
    kontak: str | None
    alamat: str | None
    is_aktif: bool


class ZonaIn(BaseModel):
    nama: str
    jenis: str
    geometri: dict
    tingkat: str | None = None


class ZonaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nama: str
    jenis: str
    geometri: dict
    tingkat: str | None
    is_aktif: bool


class ApiKeyIn(BaseModel):
    nama: str
    pemilik: str | None = None
    scope: list[str] | None = None


class ApiKeyOut(BaseModel):
    id: str
    nama: str
    prefix: str
    scope: list[str] | None
    is_aktif: bool
    created_at: datetime | None = None
    api_key: str | None = None  # hanya dikembalikan saat pembuatan


class AuditOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    actor_id: str | None
    actor_role: str | None
    aksi: str
    entitas: str | None
    entitas_id: str | None
    target_user_id: str | None
    alasan: str | None
    created_at: datetime


class SettingItem(BaseModel):
    key: str
    value: dict
    deskripsi: str | None = None


class SimulasiIn(BaseModel):
    skenario: str = "gempa_m7"
    magnitudo: float | None = None
    lat: float | None = None
    lon: float | None = None
    kedalaman_km: float | None = 10.0
    potensi_tsunami: bool = False


class BackfillIn(BaseModel):
    start: str
    end: str | None = None
    sumber: list[str] = ["USGS", "EMSC"]
