"""Sesi live location: validasi apakah user boleh mengirim posisi."""

from __future__ import annotations

from dataclasses import dataclass

from app.config.constants import LevelBencana


@dataclass
class SessionCheck:
    diizinkan: bool
    alasan: str


def boleh_live_location(
    level_bencana: str | None,
    bencana_aktif: bool,
    konsen_lokasi: bool,
    konsen_lokasi_bencana: bool,
    dalam_area: bool,
) -> SessionCheck:
    """Aturan live location.

    Hanya aktif jika:
    - tingkat bencana BESAR/DARURAT di area user,
    - user memberi konsen eksplisit lokasi + lokasi bencana,
    - bencana aktif.
    """
    if not (konsen_lokasi and konsen_lokasi_bencana):
        return SessionCheck(False, "Konsen lokasi belum diberikan")
    if not bencana_aktif:
        return SessionCheck(False, "Tidak ada bencana aktif")
    if level_bencana not in (LevelBencana.BESAR.value, LevelBencana.DARURAT.value):
        return SessionCheck(False, "Level bencana belum mencapai BESAR/DARURAT")
    if not dalam_area:
        return SessionCheck(False, "Anda di luar area bencana")
    return SessionCheck(True, "Diizinkan")
