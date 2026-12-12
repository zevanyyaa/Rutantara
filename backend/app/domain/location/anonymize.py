"""Anonimisasi posisi (grid snapping untuk agregasi)."""

from __future__ import annotations

GRID_KM = 0.5
DEG_PER_KM = 1.0 / 111.32


def to_grid(lat: float, lon: float, grid_km: float = GRID_KM) -> tuple[float, float]:
    """Snap koordinat ke grid untuk mode agregasi (tanpa identitas)."""
    step = grid_km * DEG_PER_KM
    glat = round(round(lat / step) * step, 4)
    glon = round(round(lon / step) * step, 4)
    return glat, glon


def jitter(lat: float, lon: float, radius_km: float = 0.5) -> tuple[float, float]:
    """Geser acak ringan (privacy noise) - deterministic berdasarkan grid."""
    step = radius_km * DEG_PER_KM
    import hashlib

    h = hashlib.sha1(f"{lat:.3f},{lon:.3f}".encode()).digest()  # noqa: S324
    dlat = (h[0] / 255 - 0.5) * 2 * step
    dlon = (h[1] / 255 - 0.5) * 2 * step
    return round(lat + dlat, 5), round(lon + dlon, 5)
