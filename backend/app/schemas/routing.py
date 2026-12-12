"""Skema routing & titik aman."""

from __future__ import annotations

from pydantic import BaseModel, Field


class TitikAmanOut(BaseModel):
    id: int
    nama: str
    jenis: str
    lat: float
    lon: float
    elevasi_m: float | None = None
    kapasitas: int | None = None
    alamat: str | None = None
    wilayah: str | None = None
    sumber: str | None = None
    jarak_m: float | None = None
    durasi_detik: float | None = None


class TitikAmanIn(BaseModel):
    nama: str
    jenis: str
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    elevasi_m: float | None = None
    kapasitas: int | None = None
    alamat: str | None = None
    wilayah: str | None = None


class RuteAlternatif(BaseModel):
    tujuan: TitikAmanOut
    jarak_m: float
    durasi_detik: float
    geometri: dict | None = None
    mode: str = "foot"
    sumber: str = "osrm"  # validated mapped road route
    skor: float = 0.0
    risiko: str = "rendah"
    petunjuk: list[str] = Field(default_factory=list)


class RuteOut(BaseModel):
    utama: RuteAlternatif | None = None
    alternatif: list[RuteAlternatif] = Field(default_factory=list)
    status: str = "ok"
    pesan: str = ""
    radius_km: float | None = None
    wilayah: str | None = None
    jumlah_kandidat: int | None = None


class PesisirStatusOut(BaseModel):
    is_pesisir: bool
    potensi_tsunami: bool = False
    estimasi_label: bool = False
    judul: str | None = None
    eta_detik: int | None = None
    jarak_pantai_km: float | None = None
    jalur_evakuasi: RuteOut | None = None
    pesan: str = ""
