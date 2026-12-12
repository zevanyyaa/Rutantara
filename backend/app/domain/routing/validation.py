"""Validasi geometri hasil routing sebelum dapat ditampilkan."""
from __future__ import annotations

import math
from dataclasses import dataclass

from shapely.geometry import LineString, Point

from app.config.settings import get_settings
from app.domain.geo.polygon import zona_tsunami_polygon
from app.domain.routing.hazard_filter import assess_point, total_risk
from app.domain.routing.locality import Coord, LocalScope, distance_m, valid_coord


@dataclass(frozen=True)
class ValidatedRoute:
    geometry: dict
    distance: float
    duration: float
    coords: list[Coord]
    start_offset: float
    end_offset: float


def _finite_number(value) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value) if math.isfinite(value) else None


def validate_route(route: dict, scope: LocalScope, destination: Coord,
                   tsunami_mode: bool = False) -> ValidatedRoute | None:
    """Reject broken, remote-snapped, excessive-detour, or out-of-area routes."""
    s = get_settings()
    if not isinstance(route, dict) or not scope.contains(destination):
        return None
    geometry = route.get("geometry")
    if not isinstance(geometry, dict) or geometry.get("type") != "LineString":
        return None
    raw = geometry.get("coordinates")
    if not isinstance(raw, list) or not 2 <= len(raw) <= 100_000:
        return None
    coords: list[Coord] = []
    for coord in raw:
        if not isinstance(coord, (list, tuple)) or len(coord) != 2:
            return None
        lon, lat = map(_finite_number, coord)
        if lon is None or lat is None or not valid_coord(lon, lat):
            return None
        coords.append((lon, lat))
    start_offset = distance_m(scope.origin, coords[0])
    end_offset = distance_m(destination, coords[-1])
    if max(start_offset, end_offset) > s.route_snap_max_m:
        return None
    # Check even the missing access portions against the geographic boundary,
    # but do NOT draw or claim these unverified connectors are walkable.
    full = [scope.origin, *coords, destination]
    if not scope.covers_line(full):
        return None
    distance = _finite_number(route.get("distance"))
    duration = _finite_number(route.get("duration"))
    if distance is None or duration is None or distance < 0 or duration < 0:
        return None
    geom_length = sum(distance_m(a, b) for a, b in zip(coords, coords[1:]))
    # Actual geometry and API distance must agree within tolerance for OSM arcs.
    if abs(geom_length - distance) > max(50.0, distance * 0.15):
        return None
    if geom_length > 20 and duration <= 0:
        return None
    travel = max(distance, geom_length) + start_offset + end_offset
    direct = distance_m(scope.origin, destination)
    if travel > min(scope.radius_m * s.route_max_road_factor,
                    max(500.0, direct * s.route_max_detour_ratio)):
        return None
    if tsunami_mode and not tsunami_path_allowed(full):
        return None
    return ValidatedRoute(geometry, distance, duration, coords, start_offset, end_offset)


def tsunami_path_allowed(coords: list[Coord]) -> bool:
    """Outside -> never enter; inside -> exit once and never re-enter.

    Uses complete line intersections, not vertex-only checks. Conservative with
    estimated hazard zones. Missing hazard data is not evidence of safety.
    """
    zone = zona_tsunami_polygon()
    if zone is None:
        return False
    hazard = zone.geom
    if hazard.covers(Point(coords[-1])):
        return False
    started_inside = hazard.covers(Point(coords[0]))
    exited = not started_inside
    for a, b in zip(coords, coords[1:]):
        if a == b:
            continue
        segment = LineString([a, b])
        if exited:
            if hazard.intersects(segment) and not (
                hazard.covers(Point(a)) and segment.intersection(hazard).equals(Point(a))
            ):
                return False
            continue
        intersection = segment.intersection(hazard)
        # While inside, intersection must be a connected prefix of this segment.
        if intersection.geom_type not in {"LineString", "Point"}:
            return False
        if intersection.is_empty or not intersection.covers(Point(a)):
            return False
        if not hazard.covers(Point(b)):
            exited = True
    return exited


def route_hazard_risk(coords: list[Coord], tsunami_mode: bool = False) -> float:
    """Distance-weighted exposure sampled every <= 25 m, with endpoint penalty."""
    weighted = total = 0.0
    for a, b in zip(coords, coords[1:]):
        length = distance_m(a, b)
        if not length:
            continue
        n = max(1, math.ceil(length / 25))
        for i in range(n):
            t = (i + 0.5) / n
            lon, lat = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
            weighted += total_risk(assess_point(lon, lat, tsunami_mode)) * length / n
        total += length
    end = total_risk(assess_point(*coords[-1], tsunami_mode))
    return max(end, weighted / total if total else end)
