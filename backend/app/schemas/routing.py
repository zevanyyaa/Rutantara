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


class RuangTerbukaOut(BaseModel):
    """Satu ruang terbuka terdekat beserta rute jalan kaki."""

    id: str
    nama: str
    jenis: str
    label_jenis: str
    lat: float
    lon: float
    luas_m2: float = 0.0
    # Jarak ke bangunan tinggi terdekat dan tinggi bangunan itu.
    jarak_bangunan_m: float | None = None
    tinggi_bangunan_m: float | None = None
    # Jarak minimum yang disyaratkan (1,5 x tinggi bangunan).
    jarak_aman_m: float | None = None
    aman: bool = False
    penalti: float = 0.0
    alasan_penalti: list[str] = Field(default_factory=list)
    skor: float = 0.0
    jarak_user_m: float = 0.0
    # Rute jalan kaki ke lokasi ini.
    jarak_rute_m: float | None = None
    durasi_detik: float | None = None
    geometri: dict | None = None
    sumber_rute: str = "osm_lokal"
    petunjuk: list[str] = Field(default_factory=list)


class RuangTerbukaOutRoot(BaseModel):
    lokasi: list[RuangTerbukaOut] = Field(default_factory=list)
    status: str = "ok"
    pesan: str = ""
    radius_m: int = 800
    jumlah_kandidat: int = 0
    disclaimer: str = ""


class PesisirStatusOut(BaseModel):
    is_pesisir: bool
    potensi_tsunami: bool = False
    estimasi_label: bool = False
    judul: str | None = None
    eta_detik: int | None = None
    jarak_pantai_km: float | None = None
    jalur_evakuasi: RuteOut | None = None
    pesan: str = ""
