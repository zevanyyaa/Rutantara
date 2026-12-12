"""Skema fitur family control (workspace keluarga)."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class KeluargaCreateIn(BaseModel):
    nama: str = Field(min_length=1, max_length=120)
    interval_jam: int = Field(default=3, ge=1, le=24)


class KeluargaGabungIn(BaseModel):
    kode: str = Field(min_length=4, max_length=12)


class KeluargaUpdateIn(BaseModel):
    nama: str | None = Field(default=None, min_length=1, max_length=120)
    interval_jam: int | None = Field(default=None, ge=1, le=24)
    berbagi_otomatis: bool | None = None


class AnggotaUndangIn(BaseModel):
    email: str | None = None
    telepon: str | None = None
    nama: str | None = Field(default=None, max_length=120)


class LokasiKeluargaIn(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    akurasi_m: float | None = Field(default=None, ge=0)
    sumber: str = "terjadwal"


class BencanaRingkasOut(BaseModel):
    ada: bool = False
    bencana_id: str | None = None
    level: str | None = None
    judul: str | None = None
    jarak_km: float | None = None
    potensi_tsunami: bool = False


class LokasiKeluargaOut(BaseModel):
    lat: float
    lon: float
    akurasi_m: float | None = None
    sumber: str
    diperbarui_pada: datetime
    berakhir_pada: datetime | None = None
    aktif: bool = True
    bencana: BencanaRingkasOut = BencanaRingkasOut()


class AnggotaKeluargaOut(BaseModel):
    id: int
    user_id: str | None
    nama: str
    telepon: str | None = None
    peran: str
    status: str
    izin_lokasi_bencana: bool = False
    adalah_saya: bool = False
    lokasi: LokasiKeluargaOut | None = None


class KeluargaOut(BaseModel):
    id: str
    nama: str
    kode_undangan: str
    owner_user_id: str
    interval_jam: int
    berbagi_otomatis: bool
    peran_saya: str


class KeluargaDetailOut(KeluargaOut):
    anggota: list[AnggotaKeluargaOut] = []
    jumlah_anggota: int = 0
    jumlah_terdampak: int = 0
    jumlah_waspada: int = 0
    jumlah_tanpa_kabar: int = 0
    terakhir_diperbarui: datetime | None = None
