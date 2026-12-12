"""Filter hazard: hindari zona rawan, jembatan, bibir pantai, dll."""

from __future__ import annotations

from dataclasses import dataclass

from app.domain.geo.polygon import inside_pesisir, inside_zona_rawan, inside_zona_tsunami, zona_tsunami_polygon


@dataclass
class HazardPenalty:
    faktor: str
    penalti: float  # 0..1, makin tinggi makin berbahaya
    keterangan: str


def assess_point(lon: float, lat: float, tsunami_mode: bool = False) -> list[HazardPenalty]:
    """Nilai bahaya pada satu titik (untuk titik tujuan / waypoint)."""
    penalties: list[HazardPenalty] = []
    if inside_zona_rawan(lon, lat):
        penalties.append(HazardPenalty("zona_rawan", 0.3, "Di zona rawan gempa"))
    if inside_pesisir(lon, lat):
        penalties.append(
            HazardPenalty(
                "bibir_pantai",
                0.7 if tsunami_mode else 0.4,
                "Dekat bibir pantai",
            )
        )
    if inside_zona_tsunami(lon, lat):
        penalties.append(
            HazardPenalty(
                "zona_tsunami",
                0.9 if tsunami_mode else 0.5,
                "Di zona tsunami",
            )
        )
    return penalties


def total_risk(penalties: list[HazardPenalty]) -> float:
    """Gabungkan penalti (0..1)."""
    if not penalties:
        return 0.0
    # risiko gabungan non-linear
    combined = 1.0
    for p in penalties:
        combined *= 1.0 - min(p.penalti, 0.99)
    return round(1.0 - combined, 3)


def risk_label(total: float) -> str:
    if total >= 0.7:
        return "tinggi"
    if total >= 0.35:
        return "sedang"
    return "rendah"


def endpoint_is_safe_target(lon: float, lat: float) -> bool:
    """Titik aman sebaiknya TIDAK di zona tsunami saat mode tsunami."""
    return zona_tsunami_polygon() is not None and not inside_zona_tsunami(lon, lat)
