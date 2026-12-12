"""Klasifikasi level bencana dari sebuah gempa.

- biasa   : M < 5.0
- waspada : M 5.0-5.9, atau ada laporan dirasakan warga
- besar   : M 6.0-6.9 dengan kedalaman < 70 km
- darurat : M >= 7.0, ATAU BMKG menyatakan berpotensi tsunami,
            ATAU M >= 6.5 dangkal (< 50 km) di laut dekat pesisir
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.config.constants import LevelBencana
from app.domain.disaster.rules.level_rules import LevelThresholds
from app.domain.geo.coastline import is_offshore
from app.ingestion.parsers.bmkg_json import has_tsunami_potential


@dataclass
class ClassifyInput:
    magnitudo: float
    kedalaman_km: float | None = None
    lat: float | None = None
    lon: float | None = None
    potensi_tsunami: str | None = None
    dirasakan: str | None = None
    jumlah_laporan_dirasakan: int = 0


@dataclass
class ClassifyResult:
    level: LevelBencana
    alasan: list[str] = field(default_factory=list)
    potensi_tsunami: bool = False
    faktor: dict = field(default_factory=dict)


def classify_disaster(
    data: ClassifyInput,
    thresholds: LevelThresholds | None = None,
) -> ClassifyResult:
    th = thresholds or LevelThresholds.from_settings()
    mag = data.magnitudo
    depth = data.kedalaman_km if data.kedalaman_km is not None else 10.0
    alasan: list[str] = []

    tsunami_resmi = has_tsunami_potential(data.potensi_tsunami)

    # ----- DARURAT -----
    darurat = False
    if mag >= th.darurat_mag:
        darurat = True
        alasan.append(f"Magnitudo M{mag:.1f} >= {th.darurat_mag}")
    if tsunami_resmi:
        darurat = True
        alasan.append("BMKG menyatakan berpotensi tsunami")
    offshore = False
    if data.lat is not None and data.lon is not None:
        offshore = is_offshore(data.lon, data.lat)
    if mag >= 6.5 and depth < th.darurat_shallow_km and offshore:
        darurat = True
        alasan.append(
            f"M{mag:.1f} dangkal ({depth:.0f} km) di laut dekat pesisir"
        )
    if darurat:
        return ClassifyResult(
            level=LevelBencana.DARURAT,
            alasan=alasan,
            potensi_tsunami=tsunami_resmi,
            faktor=_faktor(mag, depth, offshore, tsunami_resmi),
        )

    # ----- BESAR -----
    if mag >= th.besar_mag and depth < th.besar_depth_km:
        alasan.append(
            f"M{mag:.1f} dengan kedalaman {depth:.0f} km < {th.besar_depth_km} km"
        )
        return ClassifyResult(
            level=LevelBencana.BESAR,
            alasan=alasan,
            potensi_tsunami=tsunami_resmi,
            faktor=_faktor(mag, depth, offshore, tsunami_resmi),
        )

    # ----- WASPADA -----
    if 5.0 <= mag < 6.0:
        alasan.append(f"Magnitudo M{mag:.1f} pada rentang 5.0-5.9")
        return ClassifyResult(
            level=LevelBencana.WASPADA,
            alasan=alasan,
            potensi_tsunami=tsunami_resmi,
            faktor=_faktor(mag, depth, offshore, tsunami_resmi),
        )
    # M >= 6 tapi dalam -> tetap waspada (bukan besar karena dalam)
    if mag >= 6.0 and depth >= th.besar_depth_km:
        alasan.append(f"M{mag:.1f} dalam ({depth:.0f} km), risiko permukaan berkurang")
        return ClassifyResult(
            level=LevelBencana.WASPADA,
            alasan=alasan,
            potensi_tsunami=tsunami_resmi,
            faktor=_faktor(mag, depth, offshore, tsunami_resmi),
        )
    # Laporan dirasakan warga
    if data.jumlah_laporan_dirasakan > 0 or (data.dirasakan and data.dirasakan.strip()):
        alasan.append("Ada laporan dirasakan warga")
        return ClassifyResult(
            level=LevelBencana.WASPADA,
            alasan=alasan,
            potensi_tsunami=tsunami_resmi,
            faktor=_faktor(mag, depth, offshore, tsunami_resmi),
        )

    # ----- BIASA -----
    alasan.append(f"Magnitudo M{mag:.1f} < 5.0")
    return ClassifyResult(
        level=LevelBencana.BIASA,
        alasan=alasan,
        potensi_tsunami=tsunami_resmi,
        faktor=_faktor(mag, depth, offshore, tsunami_resmi),
    )


def _faktor(mag: float, depth: float, offshore: bool, tsunami: bool) -> dict:
    return {
        "magnitudo": mag,
        "kedalaman_km": depth,
        "offshore": offshore,
        "tsunami_resmi": tsunami,
    }
