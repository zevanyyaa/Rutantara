"""Targeting penerima alert.

Target: user dalam radius terdampak + semua user pesisir bila ada potensi tsunami.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.domain.disaster.impact import dalam_radius
from app.utils.geo_distance import haversine_km


@dataclass
class TargetUser:
    user_id: str
    lat: float | None
    lon: float | None
    is_pesisir: bool = False
    jarak_km: float | None = None
    alasan: str = "radius"


@dataclass
class TargetingResult:
    penerima: list[TargetUser] = field(default_factory=list)
    total: int = 0
    pesisir: int = 0


def build_targets(
    users: list[dict],
    epic_lat: float | None,
    epic_lon: float | None,
    radius_km: float,
    potensi_tsunami: bool = False,
    wilayah: str | None = None,
) -> TargetingResult:
    """users: list of dict dengan keys user_id, lat, lon, is_pesisir, wilayah."""
    result = TargetingResult()
    for u in users:
        uid = u["user_id"]
        lat, lon = u.get("lat"), u.get("lon")
        is_pesisir = bool(u.get("is_pesisir"))
        jarak = None
        in_radius = False
        if lat is not None and lon is not None and epic_lat is not None and epic_lon is not None:
            jarak = haversine_km(epic_lat, epic_lon, lat, lon)
            in_radius = dalam_radius(epic_lat, epic_lon, lat, lon, radius_km)

        wilayah_match = wilayah is not None and u.get("wilayah") == wilayah
        alasan = "radius"
        include = in_radius or wilayah_match

        if potensi_tsunami and is_pesisir:
            include = True
            alasan = "pesisir_tsunami"

        if include:
            result.penerima.append(
                TargetUser(
                    user_id=uid,
                    lat=lat,
                    lon=lon,
                    is_pesisir=is_pesisir,
                    jarak_km=round(jarak, 1) if jarak is not None else None,
                    alasan=alasan,
                )
            )
            if is_pesisir:
                result.pesisir += 1
    result.total = len(result.penerima)
    # pesisir lebih dulu
    result.penerima.sort(key=lambda t: (0 if t.is_pesisir else 1, t.jarak_km or 0))
    return result
