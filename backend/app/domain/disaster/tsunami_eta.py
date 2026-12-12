"""Estimasi waktu tiba (ETA) tsunami per segmen pesisir.

Wave speed default ~720 km/jam (kecepatan gelombang tsunami di laut dalam).
ETA = jarak epicenter -> titik pesisir / kecepatan. Ini ESTIMASI.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.config.settings import get_settings
from app.utils.geo_distance import haversine_km


@dataclass
class ETAHasil:
    lokasi: str
    jarak_km: float
    eta_detik: int
    eta_label: str


def estimasi_eta(
    epic_lat: float,
    epic_lon: float,
    coastal_points: list[tuple[str, float, float]],
    wave_speed_kmh: float | None = None,
) -> list[ETAHasil]:
    speed = wave_speed_kmh or get_settings().tsunami_eta_wave_speed_kmh
    hasil: list[ETAHasil] = []
    for nama, lat, lon in coastal_points:
        jarak = haversine_km(epic_lat, epic_lon, lat, lon)
        eta_detik = int(jarak / speed * 3600)
        hasil.append(
            ETAHasil(
                lokasi=nama,
                jarak_km=round(jarak, 1),
                eta_detik=eta_detik,
                eta_label=_format_eta(eta_detik),
            )
        )
    hasil.sort(key=lambda x: x.eta_detik)
    return hasil


def eta_ke_titik(
    epic_lat: float, epic_lon: float, user_lat: float, user_lon: float
) -> int:
    speed = get_settings().tsunami_eta_wave_speed_kmh
    jarak = haversine_km(epic_lat, epic_lon, user_lat, user_lon)
    return int(jarak / speed * 3600)


def _format_eta(seconds: int) -> str:
    if seconds < 60:
        return f"{seconds} detik"
    menit = seconds // 60
    if menit < 60:
        return f"{menit} menit"
    jam = menit // 60
    return f"{jam} jam {menit % 60} menit"
