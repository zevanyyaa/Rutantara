"""Skor kapasitas shelter."""

from __future__ import annotations


def capacity_score(kapasitas: int | None, max_kapasitas: int = 5000) -> float:
    """Skor 0..1 berdasarkan kapasitas (makin besar makin baik, saturasi)."""
    if not kapasitas or kapasitas <= 0:
        return 0.3  # tidak diketahui -> netral rendah
    ratio = min(kapasitas / max_kapasitas, 1.0)
    return round(0.3 + 0.7 * ratio, 3)
