"""Pemilihan kandidat titik aman (top-N sesuai mode & tujuan)."""

from __future__ import annotations

from dataclasses import dataclass

from app.utils.geo_distance import haversine_km


@dataclass
class SafePoint:
    id: int
    nama: str
    jenis: str
    lat: float
    lon: float
    elevasi_m: float | None
    kapasitas: int | None
    alamat: str | None = None
    wilayah: str | None = None


PRIORITAS_JENIS = {
    "shelter": 4,
    "tanah_tinggi": 4,
    "titik_kumpul": 3,
    "rumah_sakit": 2,
    "tempat_ibadah": 2,
    "lainnya": 1,
}


def rank_candidates(
    from_lat: float,
    from_lon: float,
    points: list[SafePoint],
    limit: int = 25,
    tsunami_mode: bool = False,
) -> list[tuple[SafePoint, float]]:
    """Ranking awal by jarak lurus + prioritas jenis (sebelum OSRM /table).

    Pada mode tsunami, titik dengan elevasi tinggi diprioritaskan.
    """
    scored: list[tuple[SafePoint, float]] = []
    for p in points:
        jarak = haversine_km(from_lat, from_lon, p.lat, p.lon)
        prior = PRIORITAS_JENIS.get(p.jenis, 1)
        # Kedekatan dominan; prioritas jenis hanya bonus kecil.
        nilai = jarak - prior * 0.025
        if tsunami_mode:
            if p.elevasi_m and p.elevasi_m >= 10:
                nilai -= 0.10
            elif not p.elevasi_m or p.elevasi_m < 3:
                nilai += 0.10
        scored.append((p, nilai))
    scored.sort(key=lambda x: x[1])
    return [(p, haversine_km(from_lat, from_lon, p.lat, p.lon)) for p, _ in scored[:limit]]
