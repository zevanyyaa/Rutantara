"""Verifikasi laporan warga."""

from __future__ import annotations

from app.config.constants import StatusLaporan


def can_verify(status: str) -> bool:
    return status == StatusLaporan.BARU.value


def next_status(aksi: str) -> str:
    if aksi == "terima":
        return StatusLaporan.TERVERIFIKASI.value
    if aksi == "tolak":
        return StatusLaporan.DITOLAK.value
    raise ValueError(f"aksi verifikasi tidak dikenal: {aksi}")


def confidence_score(jumlah_konsisten: int, jumlah_bertentangan: int) -> float:
    """Skor keyakinan 0..1 dari laporan sejenis."""
    total = jumlah_konsisten + jumlah_bertentangan
    if total == 0:
        return 0.0
    return round(jumlah_konsisten / total, 3)
