"""Batas pencarian lokal; tidak menggunakan poligon pulau kasar sebagai batas kota."""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from shapely.errors import ShapelyError
from shapely.geometry import LineString, Point, shape
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from app.config.logging_conf import get_logger
from app.config.settings import get_settings
from app.utils.geo_distance import haversine_km

log = get_logger(__name__)
Coord = tuple[float, float]  # lon, lat


def valid_coord(lon: float, lat: float) -> bool:
    return math.isfinite(lon) and math.isfinite(lat) and -180 <= lon <= 180 and -90 <= lat <= 90


def distance_m(a: Coord, b: Coord) -> float:
    return haversine_km(a[1], a[0], b[1], b[0]) * 1000


def radius_km(mode: str, tsunami_mode: bool = False) -> float:
    s = get_settings()
    radius = {"foot": s.route_foot_radius_km, "bike": s.route_bike_radius_km,
              "car": s.route_car_radius_km}.get(mode, s.route_foot_radius_km)
    if tsunami_mode:
        radius = min(radius, s.route_tsunami_radius_km)
    return max(0.0, radius)


@lru_cache(maxsize=4)
def _admin_regions(path: Path, mtime: int) -> tuple[tuple[str, BaseGeometry], ...]:
    """Load trusted local kabupaten/kota GeoJSON; merge pieces of the same region."""
    del mtime  # cache key invalidates when file is replaced
    data = json.loads(path.read_text(encoding="utf-8"))
    groups: dict[str, tuple[str, list[BaseGeometry]]] = {}
    for feature in data.get("features", []):
        props = feature.get("properties") or {}
        name = props.get("nama") or props.get("name") or props.get("wilayah")
        key = props.get("id") or props.get("kode") or name
        geom = shape(feature["geometry"])
        if not name or not key or geom.geom_type not in {"Polygon", "MultiPolygon"}:
            raise ValueError("Batas administrasi wajib memiliki nama dan Polygon/MultiPolygon")
        if geom.is_empty or not geom.is_valid:
            raise ValueError("Poligon batas administrasi tidak valid")
        groups.setdefault(str(key), (str(name), []))[1].append(geom)
    if not groups:
        raise ValueError("Batas administrasi kosong")
    return tuple((name, unary_union(parts)) for name, parts in groups.values())


@dataclass(frozen=True)
class LocalScope:
    origin: Coord
    radius_m: float
    boundary: BaseGeometry | None = None
    boundary_name: str | None = None
    available: bool = True

    def contains(self, coord: Coord) -> bool:
        if not self.available or not valid_coord(*coord):
            return False
        return (distance_m(self.origin, coord) <= self.radius_m + 1e-6
                and (self.boundary is None or self.boundary.covers(Point(coord))))

    def covers_line(self, coords: list[Coord]) -> bool:
        if not all(self.contains(c) for c in coords):
            return False
        return self.boundary is None or self.boundary.covers(LineString(coords))


def make_scope(origin: Coord, mode: str, tsunami_mode: bool = False) -> LocalScope:
    s = get_settings()
    radius = radius_km(mode, tsunami_mode) * 1000
    if not valid_coord(*origin) or radius <= 0:
        return LocalScope(origin, radius, available=False)
    path = s.geo_dir / "batas_administrasi.geojson"
    if not path.exists():
        return LocalScope(origin, radius, available=not s.route_require_admin_boundary)
    try:
        regions = _admin_regions(path, path.stat().st_mtime_ns)
        matches = [(name, geom) for name, geom in regions if geom.covers(Point(origin))]
        if matches:
            # At shared borders choose a deterministic region; never silently union cities.
            name, geom = min(matches, key=lambda item: (item[1].area, item[0]))
            return LocalScope(origin, radius, geom, name)
    except (OSError, ValueError, TypeError, KeyError, ShapelyError) as exc:
        log.warning("routing_boundary_invalid", error=str(exc))
        return LocalScope(origin, radius, available=False)
    # A supplied boundary dataset is authoritative: do not bypass a coverage gap.
    return LocalScope(origin, radius, available=False)
