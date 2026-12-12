"""Estimasi intensitas guncangan sederhana (MMI approx) & label."""

from __future__ import annotations

import math

from app.utils.geo_distance import haversine_km


def estimate_mmi(magnitudo: float, kedalaman_km: float | None, jarak_km: float) -> float:
    """Perkiraan MMI kasar (bukan pengganti shakemap resmi).

    Menggunakan relasi attenuasi sederhana (Atkinson-like) hanya untuk label.
    """
    depth = max(kedalaman_km or 10.0, 1.0)
    r = max(jarak_km, 1.0)
    # Periode getaran: log10(PGA) ~ a*M - b*log10(R)
    pga_log = 0.5 * magnitudo - math.log10(r + depth) - 1.0
    # Konversi kasar PGA (gal) -> MMI
    pga = 10**pga_log * 980
    if pga < 0.1:
        return 1.0
    return round(min(12.0, 3.66 * math.log10(pga) - 1.66), 1)


def mmi_label(mmi: float) -> str:
    tiers = [
        (3, "Tidak terasa"),
        (4, "Terasa ringan"),
        (5, "Terasa sedang"),
        (6, "Terasa kuat"),
        (7, "Sangat kuat"),
        (8, "Merusak"),
        (10, "Sangat merusak"),
        (12, "Bencana besar"),
    ]
    for batas, label in tiers:
        if mmi <= batas:
            return label
    return "Bencana besar"


def intensity_at(
    mag: float, lat: float, lon: float, depth_km: float | None, user_lat: float, user_lon: float
) -> tuple[float, str, float]:
    """Kembalikan (mmi, label, jarak_km) untuk posisi user."""
    jarak = haversine_km(lat, lon, user_lat, user_lon)
    mmi = estimate_mmi(mag, depth_km, jarak)
    return mmi, mmi_label(mmi), round(jarak, 1)
