"""Mesin status lifecycle bencana: mulai -> eskalasi -> akhiri."""

from __future__ import annotations

from dataclasses import dataclass

from app.config.constants import LevelBencana


@dataclass
class LifecycleAction:
    aksi: str  # mulai | eskalasi | turun | akhiri | tetap
    level_lama: str | None
    level_baru: str | None
    perlu_alert: bool
    alasan: str


def next_state(
    level_lama: str | None,
    level_baru: str,
    bencana_aktif: bool,
) -> LifecycleAction:
    """Tentukan aksi lifecycle berdasarkan level baru vs lama."""
    if not bencana_aktif:
        return LifecycleAction(
            aksi="mulai",
            level_lama=None,
            level_baru=level_baru,
            perlu_alert=level_baru not in ("biasa",),
            alasan="Bencana baru dimulai",
        )

    lama = LevelBencana(level_lama) if level_lama else LevelBencana.BIASA
    baru = LevelBencana(level_baru)
    if baru.urutan > lama.urutan:
        return LifecycleAction(
            aksi="eskalasi",
            level_lama=level_lama,
            level_baru=level_baru,
            perlu_alert=True,
            alasan=f"Eskalasi dari {lama.label_id} ke {baru.label_id}",
        )
    if baru.urutan < lama.urutan:
        return LifecycleAction(
            aksi="turun",
            level_lama=level_lama,
            level_baru=level_baru,
            perlu_alert=baru in (LevelBencana.WASPADA, LevelBencana.BESAR),
            alasan=f"Penurunan level dari {lama.label_id} ke {baru.label_id}",
        )
    return LifecycleAction(
        aksi="tetap",
        level_lama=level_lama,
        level_baru=level_baru,
        perlu_alert=False,
        alasan="Level tidak berubah",
    )
