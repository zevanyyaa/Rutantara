"""Logika tsunami.

Sumber utama: field Potensi dari BMKG. Aturan sendiri (magnitudo, kedalaman,
lokasi laut) hanya cadangan dan WAJIB diberi label
"estimasi sistem, bukan peringatan resmi".
"""

from __future__ import annotations

from dataclasses import dataclass

from app.domain.disaster.rules.level_rules import LevelThresholds
from app.domain.geo.coastline import is_offshore
from app.ingestion.parsers.bmkg_json import has_tsunami_potential

ESTIMASI_LABEL = "estimasi sistem, bukan peringatan resmi"


@dataclass
class TsunamiAssessment:
    berpotensi: bool
    resmi: bool  # dari BMKG
    estimasi: bool  # dari sistem (cadangan)
    label: str | None
    alasan: str


def assess_tsunami(
    magnitudo: float,
    kedalaman_km: float | None,
    lat: float | None,
    lon: float | None,
    potensi_bmkg: str | None,
    thresholds: LevelThresholds | None = None,
) -> TsunamiAssessment:
    # 1. Prioritas: BMKG resmi
    if has_tsunami_potential(potensi_bmkg):
        return TsunamiAssessment(
            berpotensi=True,
            resmi=True,
            estimasi=False,
            label=None,
            alasan="BMKG menyatakan gempa berpotensi tsunami",
        )
    if potensi_bmkg and "tidak" in potensi_bmkg.lower():
        return TsunamiAssessment(
            berpotensi=False,
            resmi=True,
            estimasi=False,
            label=None,
            alasan="BMKG menyatakan tidak berpotensi tsunami",
        )

    # 2. Cadangan: aturan sistem (M >= 6.5, dangkal, laut)
    th = thresholds or LevelThresholds.from_settings()
    depth = kedalaman_km if kedalaman_km is not None else 10.0
    offshore = bool(lat is not None and lon is not None and is_offshore(lon, lat))
    if magnitudo >= th.besar_mag + 0.5 and depth < th.darurat_shallow_km and offshore:
        return TsunamiAssessment(
            berpotensi=True,
            resmi=False,
            estimasi=True,
            label=ESTIMASI_LABEL,
            alasan=(
                f"Estimasi sistem: M{magnitudo:.1f} dangkal di laut. "
                f"{ESTIMASI_LABEL}. Ikuti arahan BMKG."
            ),
        )

    return TsunamiAssessment(
        berpotensi=False,
        resmi=False,
        estimasi=False,
        label=None,
        alasan="Tidak ada indikasi tsunami",
    )
