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


def bencana_terdekat(items: list, lat: float | None, lon: float | None):
    """Bencana terdekat ke titik; tanpa titik atau koordinat, yang pertama (terbaru)."""
    berlokasi = [b for b in items if b.lat is not None and b.lon is not None]
    if lat is None or lon is None or not berlokasi:
        return items[0] if items else None
    return min(berlokasi, key=lambda b: haversine_km(b.lat, b.lon, lat, lon))


def dalam_radius(
    epic_lat: float, epic_lon: float, lat: float, lon: float, radius_km: float
) -> bool:
    return haversine_km(epic_lat, epic_lon, lat, lon) <= radius_km
