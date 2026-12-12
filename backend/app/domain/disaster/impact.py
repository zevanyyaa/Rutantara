"""Analisis dampak: siapa yang terkena radius, jarak, intensitas."""

from __future__ import annotations

from dataclasses import dataclass

from app.domain.disaster.intensity import intensity_at
from app.utils.geo_distance import haversine_km


@dataclass
class ImpactInfo:
    user_id: str
    jarak_km: float
    mmi: float
    mmi_label: str
    terdampak: bool


def hitung_dampak(
    mag: float,
    epic_lat: float,
    epic_lon: float,
    depth_km: float | None,
    radius_km: float,
    users: list[tuple[str, float, float]],
) -> list[ImpactInfo]:
    """Untuk daftar user (id, lat, lon) hitung dampak."""
    out: list[ImpactInfo] = []
    for user_id, lat, lon in users:
        jarak = haversine_km(epic_lat, epic_lon, lat, lon)
        mmi, label, j = intensity_at(mag, epic_lat, epic_lon, depth_km, lat, lon)
        out.append(
            ImpactInfo(
                user_id=user_id,
                jarak_km=j,
                mmi=mmi,
                mmi_label=label,
                terdampak=jarak <= radius_km,
            )
        )
    return out


def radius_terdampak(mag: float) -> float:
    """Radius terdampak kasar berdasarkan magnitudo (km)."""
    if mag >= 7.0:
        return 300.0
    if mag >= 6.0:
        return 150.0
    if mag >= 5.0:
        return 70.0
    return 30.0


def dalam_radius(
    epic_lat: float, epic_lon: float, lat: float, lon: float, radius_km: float
) -> bool:
    return haversine_km(epic_lat, epic_lon, lat, lon) <= radius_km
