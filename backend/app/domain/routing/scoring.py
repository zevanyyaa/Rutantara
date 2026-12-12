"""Score local routes using road travel time, mapped exposure and capacity."""
from __future__ import annotations

from dataclasses import dataclass

from app.domain.routing.capacity import capacity_score


@dataclass
class RouteCandidate:
    titik_aman_id: int
    durasi_detik: float
    jarak_m: float
    risiko: float
    kapasitas: int | None
    mode: str = "foot"
    elevasi_m: float | None = None

    @property
    def waktu_menit(self) -> float:
        return round(self.durasi_detik / 60, 1)


def score_route(c: RouteCandidate, tsunami_mode: bool = False) -> float:
    time_scale = {"foot": 600, "bike": 480, "car": 480}.get(c.mode, 600)
    distance_scale = {"foot": 1000, "bike": 2000, "car": 3000}.get(c.mode, 1000)
    speed = 1 / (1 + max(0.0, c.durasi_detik) / time_scale)
    proximity = 1 / (1 + max(0.0, c.jarak_m) / distance_scale)
    safety = 1 - max(0.0, min(c.risiko, 1.0))
    capacity = capacity_score(c.kapasitas)
    if tsunami_mode:
        elevation = max(0.0, min((c.elevasi_m or 0) / 50, 1.0))
        total = 0.39 * speed + 0.15 * proximity + 0.36 * safety + 0.05 * capacity + 0.05 * elevation
    else:
        total = 0.45 * speed + 0.25 * proximity + 0.25 * safety + 0.05 * capacity
    return round(total, 4)
