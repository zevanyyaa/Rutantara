"""Logika laporan gempa dirasakan."""

from __future__ import annotations

from collections import defaultdict

from app.utils.geo_distance import haversine_km

MMI_SCALE = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"]


def normalize_intensity(raw: str | None) -> str | None:
    """Normalisasi intensitas ke romawi valid (II-III -> III -> 'III')."""
    if not raw:
        return None
    token = raw.upper().split("-")[-1].strip()
    return token if token in MMI_SCALE else None


def aggregate_felt(reports: list[dict]) -> dict:
    """Agregasi laporan dirasakan (radius & intensitas dominan)."""
    if not reports:
        return {"jumlah": 0, "pusat": None, "intensitas_dominan": None}
    counts: dict[str, int] = defaultdict(int)
    lats, lons = [], []
    for r in reports:
        if r.get("intensitas"):
            counts[r["intensitas"]] += 1
        if r.get("lat") is not None and r.get("lon") is not None:
            lats.append(r["lat"])
            lons.append(r["lon"])
    pusat = (sum(lats) / len(lats), sum(lons) / len(lons)) if lats else None
    dominan = max(counts.items(), key=lambda x: x[1])[0] if counts else None
    return {"jumlah": len(reports), "pusat": pusat, "intensitas_dominan": dominan}


def spread_radius_km(reports: list[dict], pusat: tuple[float, float] | None) -> float:
    if not pusat or not reports:
        return 0.0
    jarak = [
        haversine_km(pusat[0], pusat[1], r["lat"], r["lon"])
        for r in reports
        if r.get("lat") is not None and r.get("lon") is not None
    ]
    return round(max(jarak, default=0.0), 1)
