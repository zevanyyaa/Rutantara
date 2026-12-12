"""Jarak & arah geografis (wrapper domain)."""

from __future__ import annotations

from app.utils.geo_distance import bearing_deg, haversine_km


class Jarak:
    def __init__(self, lat: float, lon: float) -> None:
        self.lat = lat
        self.lon = lon

    def ke(self, lat: float, lon: float) -> float:
        return round(haversine_km(self.lat, self.lon, lat, lon), 2)

    def arah_ke(self, lat: float, lon: float) -> float:
        return round(bearing_deg(self.lat, self.lon, lat, lon), 1)


def jarak_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    return round(haversine_km(lat1, lon1, lat2, lon2), 2)


def arah_mata_angin(bearing: float) -> str:
    """Konversi bearing -> arah mata angin Bahasa Indonesia."""
    arah = ["Utara", "Timur Laut", "Timur", "Tenggara", "Selatan", "Barat Daya", "Barat", "Barat Laut"]
    idx = int((bearing + 22.5) // 45) % 8
    return arah[idx]
