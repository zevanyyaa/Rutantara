"""RBAC + scope wilayah untuk petugas."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from app.config.constants import Role
from app.core.exceptions import PermissionErrorR


class Aksi(str, Enum):
    LIHAT_OVERVIEW = "lihat_overview"
    LIHAT_PETA_LIVE = "lihat_peta_live"
    KELOLA_BENCANA = "kelola_bencana"
    KIRIM_ALERT = "kirim_alert"
    LIHAT_LAPORAN = "lihat_laporan"
    VERIFIKASI_LAPORAN = "verifikasi_laporan"
    LIHAT_ARSIP = "lihat_arsip"
    LIHAT_SUMBER = "lihat_sumber"
    BACKFILL = "backfill"
    KELOLA_TITIK_AMAN = "kelola_titik_aman"
    KELOLA_ZONA = "kelola_zona"
    KELOLA_USER = "kelola_user"
    KELOLA_INSTANSI = "kelola_instansi"
    LIHAT_AUDIT = "lihat_audit"
    KELOLA_SETTINGS = "kelola_settings"
    LIHAT_LOKASI = "lihat_lokasi"
    SIMULASI = "simulasi"
    KELOLA_APIKEY = "kelola_apikey"


# Peta izin per role
ROLE_PERMISSIONS: dict[str, set[Aksi]] = {
    Role.WARGA.value: set(),
    Role.PETUGAS.value: {
        Aksi.LIHAT_OVERVIEW,
        Aksi.LIHAT_PETA_LIVE,
        Aksi.KELOLA_BENCANA,
        Aksi.KIRIM_ALERT,
        Aksi.LIHAT_LAPORAN,
        Aksi.VERIFIKASI_LAPORAN,
        Aksi.LIHAT_ARSIP,
        Aksi.LIHAT_SUMBER,
        Aksi.LIHAT_LOKASI,
        Aksi.SIMULASI,
    },
    Role.ADMIN.value: set(Aksi),
}


@dataclass
class Principal:
    """Subjek terautentikasi dengan role & scope wilayah."""

    user_id: str
    role: str
    wilayah_tugas: str | None = None
    instansi_id: int | None = None

    @property
    def is_admin(self) -> bool:
        return self.role == Role.ADMIN.value

    @property
    def is_petugas(self) -> bool:
        return self.role == Role.PETUGAS.value

    @property
    def is_staff(self) -> bool:
        return self.role in (Role.ADMIN.value, Role.PETUGAS.value)

    def can(self, aksi: Aksi) -> bool:
        return aksi in ROLE_PERMISSIONS.get(self.role, set())

    def require(self, aksi: Aksi) -> None:
        if not self.can(aksi):
            raise PermissionErrorR(f"Role '{self.role}' tidak punya izin '{aksi.value}'")

    def in_scope(self, wilayah: str | None) -> bool:
        """Admin tanpa batas; petugas dibatasi wilayah tugas."""
        if self.is_admin:
            return True
        if self.wilayah_tugas is None:
            return True
        return wilayah is None or wilayah == self.wilayah_tugas


def can(role: str, aksi: Aksi) -> bool:
    return aksi in ROLE_PERMISSIONS.get(role, set())
