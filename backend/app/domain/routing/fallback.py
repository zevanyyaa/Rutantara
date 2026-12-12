"""Legacy estimasi jarak lurus; tidak dipakai oleh layanan rute aman."""

from __future__ import annotations

from app.utils.geo_distance import bearing_deg, haversine_km


def garis_lurus_route(
    from_lat: float,
    from_lon: float,
    to_lat: float,
    to_lon: float,
    mode: str = "foot",
) -> dict:
    """Bangun rute fallback berupa garis lurus (LineString) + jarak & estimasi waktu."""
    jarak_km = haversine_km(from_lat, from_lon, to_lat, to_lon)
    kecepatan = {"foot": 5.0, "bike": 15.0, "car": 40.0}.get(mode, 5.0)
    durasi = int(jarak_km / kecepatan * 3600)
    bearing = bearing_deg(from_lat, from_lon, to_lat, to_lon)
    return {
        "geometri": {
            "type": "LineString",
            "coordinates": [[from_lon, from_lat], [to_lon, to_lat]],
        },
        "jarak_m": round(jarak_km * 1000, 1),
        "durasi_detik": durasi,
        "sumber": "fallback",
        "bearing": round(bearing, 1),
        "catatan": "Estimasi garis lurus, bukan rute jalan atau petunjuk evakuasi.",
    }
