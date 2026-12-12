"""Analisis pesisir: cek pesisir & jarak ke garis pantai (approx)."""

from __future__ import annotations

import math

from app.domain.geo.polygon import inside_pesisir, inside_zona_tsunami

# Approx derajat per km pada lintang Indonesia (~radius bumi)
DEG_PER_KM = 1.0 / 111.32


def is_coastal(lon: float, lat: float) -> bool:
    return inside_pesisir(lon, lat) or inside_zona_tsunami(lon, lat)


def is_offshore(lon: float, lat: float) -> bool:
    """Deteksi laut lepas: tidak di daratan tapi dekat wilayah Indonesia."""
    from app.domain.geo.polygon import inside_indonesia, inside_zona_rawan

    if not inside_indonesia(lon, lat):
        return False
    # Jika di zona rawan (daratan+buffer) tapi tidak pesisir, cenderung daratan.
    daratan = inside_zona_rawan(lon, lat) and not inside_pesisir(lon, lat)
    return not daratan


def approx_distance_coast_km(lon: float, lat: float) -> float:
    """Perkiraan jarak ke pesisir: 0 bila pesisir, naik bila menjauh ke laut.

    Inexpensive approximation (bukan geodesik penuh): geser titik keluar hingga
    menemukan pesisir / daratan. Cukup untuk label jarak.
    """
    if inside_pesisir(lon, lat):
        return 0.0
    # Telusuri arah radial 8 arah untuk menemukan pesisir terdekat.
    best = float("inf")
    for angle in range(0, 360, 45):
        rad = math.radians(angle)
        for step_km in range(5, 300, 5):
            dlon = math.cos(rad) * step_km * DEG_PER_KM / max(math.cos(math.radians(lat)), 0.2)
            dlat = math.sin(rad) * step_km * DEG_PER_KM
            if inside_pesisir(lon + dlon, lat + dlat):
                best = min(best, float(step_km))
                break
    return round(best, 1) if best != float("inf") else 999.0
