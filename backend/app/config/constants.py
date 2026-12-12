"""Konstanta domain yang dipakai lintas modul."""

from __future__ import annotations

from enum import Enum

# ---------------------------------------------------------------
# Sumber data
# ---------------------------------------------------------------


class Sumber(str, Enum):
    ISC = "ISC"
    USGS = "USGS"
    EMSC = "EMSC"
    BMKG = "BMKG"

    @classmethod
    def historis_priority(cls) -> list[str]:
        return [cls.ISC.value, cls.USGS.value, cls.EMSC.value]

    @classmethod
    def realtime_priority(cls) -> list[str]:
        return [cls.BMKG.value, cls.EMSC.value, cls.USGS.value]

    @classmethod
    def priority(cls, sumber: str, realtime: bool) -> int:
        order = (
            cls.realtime_priority() if realtime else cls.historis_priority()
        )
        try:
            return order.index(sumber)
        except ValueError:
            return len(order)


# ---------------------------------------------------------------
# Wilayah Indonesia
# ---------------------------------------------------------------

WILAYAH_LIST = [
    "Sumatra",
    "Jawa",
    "Kalimantan",
    "Sulawesi",
    "Bali-Nusa Tenggara",
    "Maluku",
    "Papua",
    "Laut/Lepas Pantai",
]

# ---------------------------------------------------------------
# Level bencana
# ---------------------------------------------------------------


class LevelBencana(str, Enum):
    BIASA = "biasa"
    WASPADA = "waspada"
    BESAR = "besar"
    DARURAT = "darurat"

    @property
    def urutan(self) -> int:
        return {self.BIASA: 0, self.WASPADA: 1, self.BESAR: 2, self.DARURAT: 3}[self]

    @property
    def label_id(self) -> str:
        return {
            self.BIASA: "Biasa",
            self.WASPADA: "Waspada",
            self.BESAR: "Besar",
            self.DARURAT: "Darurat",
        }[self]


# ---------------------------------------------------------------
# Lifecycle bencana
# ---------------------------------------------------------------


class StatusBencana(str, Enum):
    AKTIF = "aktif"
    SELESAI = "selesai"


# ---------------------------------------------------------------
# Role pengguna
# ---------------------------------------------------------------


class Role(str, Enum):
    WARGA = "warga"
    PETUGAS = "petugas"
    ADMIN = "admin"


# ---------------------------------------------------------------
# Status alert & delivery
# ---------------------------------------------------------------


class StatusAlert(str, Enum):
    DRAFT = "draft"
    TERJADWAL = "terjadwal"
    MENGIRIM = "mengirim"
    TERKIRIM = "terkirim"
    DITARIK = "ditarik"
    GAGAL = "gagal"


class StatusDelivery(str, Enum):
    PENDING = "pending"
    TERKIRIM = "terkirim"
    GAGAL = "gagal"
    DILEWATI = "dilewati"


class KanalAlert(str, Enum):
    PUSH = "push"
    EMAIL = "email"
    SMS = "sms"
    WHATSAPP = "whatsapp"
    TELEGRAM = "telegram"


# ---------------------------------------------------------------
# Status sumber data
# ---------------------------------------------------------------


class StatusSumber(str, Enum):
    ONLINE = "online"
    OFFLINE = "offline"
    DEGRADED = "degraded"
    UNKNOWN = "unknown"


# ---------------------------------------------------------------
# Mode transport / rute
# ---------------------------------------------------------------


class ModeTransport(str, Enum):
    CAR = "car"
    FOOT = "foot"
    BIKE = "bike"


class JenisTitikAman(str, Enum):
    SHELTER = "shelter"
    TITIK_KUMPUL = "titik_kumpul"
    RUMAH_SAKIT = "rumah_sakit"
    TANAH_TINGGI = "tanah_tinggi"
    TEMPAT_IBADAH = "tempat_ibadah"
    LAINNYA = "lainnya"


# ---------------------------------------------------------------
# Laporan warga
# ---------------------------------------------------------------


class StatusLaporan(str, Enum):
    BARU = "baru"
    TERVERIFIKASI = "terverifikasi"
    DITOLAK = "ditolak"


# ---------------------------------------------------------------
# Zona waktu tampilan
# ---------------------------------------------------------------

TZ_OPTIONS = {
    "WIB": "Asia/Jakarta",
    "WITA": "Asia/Makassar",
    "WIT": "Asia/Jayapura",
    "UTC": "UTC",
}

# Kata kunci lokasi negara lain (untuk filter teks). Case-insensitive.
FOREIGN_LOCATION_KEYWORDS = [
    "Malaysia",
    "Philippines",
    "Filipina",
    "Papua New Guinea",
    "Papua Nugini",
    "Timor",
    "Timor-Leste",
    "Timor Leste",
    "Australia",
    "Singapore",
    "Singapura",
    "Brunei",
    "Thailand",
    "India",
    "Nicobar",
    "Andaman",
]
