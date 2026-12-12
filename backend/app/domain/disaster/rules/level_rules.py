"""Aturan level bencana (ambang default, dapat diubah admin)."""

from __future__ import annotations

from dataclasses import dataclass

from app.config.settings import get_settings


@dataclass
class LevelThresholds:
    besar_mag: float = 6.0
    darurat_mag: float = 7.0
    besar_depth_km: float = 70.0
    darurat_shallow_km: float = 50.0
    darurat_near_coast_km: float = 100.0

    @classmethod
    def from_settings(cls) -> LevelThresholds:
        s = get_settings()
        return cls(
            besar_mag=s.level_besar_mag,
            darurat_mag=s.level_darurat_mag,
            besar_depth_km=s.level_besar_depth_km,
            darurat_shallow_km=s.level_darurat_shallow_km,
            darurat_near_coast_km=s.level_darurat_near_coast_km,
        )

    @classmethod
    def from_dict(cls, data: dict) -> LevelThresholds:
        base = cls.from_settings()
        return cls(
            besar_mag=float(data.get("besar_mag", base.besar_mag)),
            darurat_mag=float(data.get("darurat_mag", base.darurat_mag)),
            besar_depth_km=float(data.get("besar_depth_km", base.besar_depth_km)),
            darurat_shallow_km=float(data.get("darurat_shallow_km", base.darurat_shallow_km)),
            darurat_near_coast_km=float(
                data.get("darurat_near_coast_km", base.darurat_near_coast_km)
            ),
        )
