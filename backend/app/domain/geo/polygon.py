"""Pemuatan & uji poligon Indonesia (shapely prepared geometry)."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from shapely.geometry import Point, shape
from shapely.geometry.base import BaseGeometry
from shapely.prepared import PreparedGeometry, prep

from app.config.logging_conf import get_logger
from app.config.settings import get_settings

log = get_logger(__name__)


def load_featurecollection_geometry(path: Path) -> BaseGeometry | None:
    """Baca GeoJSON FeatureCollection/Geometry, gabungkan ke satu geometri."""
    if not path.exists():
        log.warning("geojson_tidak_ada", path=str(path))
        return None
    with path.open(encoding="utf-8") as f:
        data = json.load(f)
    geoms = []
    if data.get("type") == "FeatureCollection":
        for feat in data.get("features", []):
            geom = feat.get("geometry")
            if geom:
                geoms.append(shape(geom))
    elif data.get("type") == "Feature":
        geoms.append(shape(data["geometry"]))
    else:
        geoms.append(shape(data))
    if not geoms:
        return None
    from shapely.ops import unary_union

    return unary_union(geoms)


class PreparedPolygon:
    """Wrapper geometri + prepared cache."""

    def __init__(self, geom: BaseGeometry) -> None:
        self.geom = geom
        self._prepared: PreparedGeometry = prep(geom)

    def contains_point(self, lon: float, lat: float) -> bool:
        p = Point(lon, lat)
        return bool(self._prepared.contains(p) or self._prepared.covers(p))

    @property
    def bounds(self) -> tuple[float, float, float, float]:
        return self.geom.bounds


@lru_cache
def indonesia_polygon() -> PreparedPolygon | None:
    """Poligon Indonesia (daratan + ZEE) ter-cache."""
    path = get_settings().geo_dir / "indonesia.geojson"
    geom = load_featurecollection_geometry(path)
    return PreparedPolygon(geom) if geom is not None else None


@lru_cache
def pesisir_polygon() -> PreparedPolygon | None:
    path = get_settings().geo_dir / "pesisir.geojson"
    geom = load_featurecollection_geometry(path)
    return PreparedPolygon(geom) if geom is not None else None


@lru_cache
def zona_tsunami_polygon() -> PreparedPolygon | None:
    path = get_settings().geo_dir / "zona_tsunami.geojson"
    geom = load_featurecollection_geometry(path)
    return PreparedPolygon(geom) if geom is not None else None


@lru_cache
def zona_rawan_polygon() -> PreparedPolygon | None:
    path = get_settings().geo_dir / "zona_rawan_gempa.geojson"
    geom = load_featurecollection_geometry(path)
    return PreparedPolygon(geom) if geom is not None else None


def _in_bbox(lon: float, lat: float, bounds: tuple[float, float, float, float]) -> bool:
    minx, miny, maxx, maxy = bounds
    return minx <= lon <= maxx and miny <= lat <= maxy


def inside_indonesia(lon: float, lat: float) -> bool:
    """Cek apakah titik di dalam wilayah Indonesia (bbox dulu lalu poligon)."""
    poly = indonesia_polygon()
    if poly is None:
        # tanpa data: fallback ke bbox kasar
        s = get_settings()
        return s.idn_min_lon <= lon <= s.idn_max_lon and s.idn_min_lat <= lat <= s.idn_max_lat
    if not _in_bbox(lon, lat, poly.bounds):
        return False
    return poly.contains_point(lon, lat)


def inside_pesisir(lon: float, lat: float) -> bool:
    poly = pesisir_polygon()
    if poly is None:
        return False
    if not _in_bbox(lon, lat, poly.bounds):
        return False
    return poly.contains_point(lon, lat)


def inside_zona_tsunami(lon: float, lat: float) -> bool:
    poly = zona_tsunami_polygon()
    if poly is None:
        return False
    if not _in_bbox(lon, lat, poly.bounds):
        return False
    return poly.contains_point(lon, lat)


def inside_zona_rawan(lon: float, lat: float) -> bool:
    poly = zona_rawan_polygon()
    if poly is None:
        return False
    if not _in_bbox(lon, lat, poly.bounds):
        return False
    return poly.contains_point(lon, lat)


def reset_cache() -> None:
    """Reset cache (untuk test / hot-reload geodata)."""
    indonesia_polygon.cache_clear()
    pesisir_polygon.cache_clear()
    zona_tsunami_polygon.cache_clear()
    zona_rawan_polygon.cache_clear()
