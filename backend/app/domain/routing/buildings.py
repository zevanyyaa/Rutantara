"""Deteksi gedung besar dan paparan bangunan di sepanjang rute."""

from __future__ import annotations

import asyncio
import math
import time
from dataclasses import dataclass
from typing import Any

import httpx

from app.config.logging_conf import get_logger
from app.config.settings import get_settings

log = get_logger(__name__)

_METER_PER_DEG_LAT = 110_540.0
_METER_PER_DEG_LON = 111_320.0
_CACHE_TTL_SECONDS = 600.0
_BANGUNAN_BESAR = {
    "apartments",
    "commercial",
    "hotel",
    "office",
    "mall",
    "retail",
    "school",
    "university",
    "hospital",
    "government",
    "industrial",
    "warehouse",
    "stadium",
    "train_station",
    "airport",
}
_BANGUNAN_BESAR_RE = "|".join(sorted(_BANGUNAN_BESAR))


@dataclass(frozen=True)
class LargeBuilding:
    lat: float
    lon: float
    radius_m: float
    area_m2: float
    levels: float | None = None
    height_m: float | None = None
    nama: str | None = None


@dataclass(frozen=True)
class BuildingExposure:
    count: int = 0
    score: float = 0.0
    nearest_m: float | None = None


def _parse_number(value: Any) -> float | None:
    if value is None:
        return None
    text = str(value).strip().replace(",", ".")
    if not text:
        return None
    try:
        return float(text.split()[0])
    except (IndexError, ValueError):
        return None


def _polygon_area_m2(coords: list[tuple[float, float]]) -> float:
    if len(coords) < 3:
        return 0.0
    lon0, lat0 = coords[0]
    kx = _METER_PER_DEG_LON * math.cos(math.radians(lat0))
    ky = _METER_PER_DEG_LAT
    points = [((lon - lon0) * kx, (lat - lat0) * ky) for lon, lat in coords]
    area = 0.0
    for (x1, y1), (x2, y2) in zip(points, points[1:], strict=False):
        area += x1 * y2 - x2 * y1
    return abs(area) / 2.0


def _sample_route(coords: list[list[float]], step_m: float = 20.0) -> list[tuple[float, float]]:
    if len(coords) < 2:
        return []
    lat0 = coords[0][1]
    kx = _METER_PER_DEG_LON * math.cos(math.radians(lat0))
    ky = _METER_PER_DEG_LAT
    samples: list[tuple[float, float]] = []
    for (lon1, lat1), (lon2, lat2) in zip(coords, coords[1:], strict=False):
        dx = (lon2 - lon1) * kx
        dy = (lat2 - lat1) * ky
        panjang = math.hypot(dx, dy)
        n = max(1, math.ceil(panjang / step_m))
        for i in range(n):
            t = i / n
            samples.append((lon1 + (lon2 - lon1) * t, lat1 + (lat2 - lat1) * t))
    samples.append((coords[-1][0], coords[-1][1]))
    return samples


def route_building_exposure(
    geometry: dict | None,
    buildings: list[LargeBuilding],
    buffer_m: float,
) -> BuildingExposure:
    """Hitung berapa gedung besar yang dilewati rute dalam radius buffer."""
    if not geometry or not buildings:
        return BuildingExposure()
    coords = geometry.get("coordinates")
    if not coords or len(coords) < 2:
        return BuildingExposure()

    samples = _sample_route(coords)
    if not samples:
        return BuildingExposure()

    lon0, lat0 = samples[0]
    kx = _METER_PER_DEG_LON * math.cos(math.radians(lat0))
    ky = _METER_PER_DEG_LAT
    sample_xy = [((lon - lon0) * kx, (lat - lat0) * ky) for lon, lat in samples]
    building_xy = [
        ((b.lon - lon0) * kx, (b.lat - lat0) * ky, b.radius_m) for b in buildings
    ]

    hits: set[int] = set()
    nearest = math.inf
    for sx, sy in sample_xy:
        for idx, (bx, by, radius) in enumerate(building_xy):
            jarak = max(0.0, math.hypot(sx - bx, sy - by) - radius)
            if jarak < nearest:
                nearest = jarak
            if jarak <= buffer_m:
                hits.add(idx)

    count = len(hits)
    score = min(1.0, count / 8.0)
    return BuildingExposure(
        count=count,
        score=round(score, 4),
        nearest_m=round(nearest, 1) if nearest != math.inf else None,
    )


def _radius_bangunan(
    levels: float | None,
    height: float | None,
    building_type: str | None,
) -> float:
    if levels is not None and levels > 0:
        return max(8.0, min(45.0, levels * 2.5))
    if height is not None and height > 0:
        return max(8.0, min(45.0, height * 0.5))
    if building_type in _BANGUNAN_BESAR:
        return 18.0
    return 8.0


def _buildings_from_payload(payload: dict, settings: Any) -> list[LargeBuilding]:
    buildings: list[LargeBuilding] = []
    for element in payload.get("elements", []):
        tags = element.get("tags") or {}
        levels = _parse_number(tags.get("building:levels"))
        height = _parse_number(tags.get("height"))
        building_type = tags.get("building")
        besar = (
            building_type in _BANGUNAN_BESAR
            or (levels is not None and levels >= settings.building_large_levels)
            or (height is not None and height >= settings.building_large_height_m)
        )
        if not besar:
            continue

        center = element.get("center") or {}
        lat = center.get("lat")
        lon = center.get("lon")
        if lat is None or lon is None:
            bounds = element.get("bounds") or {}
            if "minlat" in bounds and "maxlat" in bounds:
                lat = (float(bounds["minlat"]) + float(bounds["maxlat"])) / 2.0
                lon = (float(bounds["minlon"]) + float(bounds["maxlon"])) / 2.0
        if lat is None or lon is None:
            continue

        buildings.append(
            LargeBuilding(
                lat=float(lat),
                lon=float(lon),
                radius_m=_radius_bangunan(levels, height, building_type),
                area_m2=0.0,
                levels=levels,
                height_m=height,
                nama=tags.get("name"),
            )
        )
    return buildings


class OverpassBuildingClient:
    """Ambil footprint gedung besar dari OSM Overpass."""

    def __init__(self) -> None:
        self._s = get_settings()
        self._cache: dict[tuple[float, float, float, float], tuple[float, list[LargeBuilding]]] = {}
        self._tasks: dict[tuple[float, float, float, float], asyncio.Task] = {}
        self._failed_until: dict[tuple[float, float, float, float], float] = {}

    async def fetch_large_buildings(
        self,
        min_lat: float,
        min_lon: float,
        max_lat: float,
        max_lon: float,
        wait_seconds: float | None = None,
    ) -> list[LargeBuilding] | None:
        if not (self._s.overpass_enabled and self._s.building_avoid_enabled):
            return None
        span = max(max_lat - min_lat, max_lon - min_lon)
        if span > self._s.building_query_max_span_deg:
            log.warning("overpass_bbox_too_large", span_deg=round(span, 4))
            return None

        key = (
            round(min_lat, 3),
            round(min_lon, 3),
            round(max_lat, 3),
            round(max_lon, 3),
        )
        now = time.monotonic()
        cached = self._cache.get(key)
        if cached and now - cached[0] < _CACHE_TTL_SECONDS:
            return cached[1]
        if now < self._failed_until.get(key, 0.0):
            return None

        if wait_seconds is None:
            result = await self._fetch_remote(min_lat, min_lon, max_lat, max_lon)
            if result is not None:
                self._cache[key] = (time.monotonic(), result)
                self._failed_until.pop(key, None)
            else:
                self._failed_until[key] = time.monotonic() + 60.0
            return result

        task = self._tasks.get(key)
        if task is None:
            task = asyncio.create_task(
                self._fetch_and_cache(key, min_lat, min_lon, max_lat, max_lon)
            )
            self._tasks[key] = task
        try:
            return await asyncio.wait_for(asyncio.shield(task), timeout=wait_seconds)
        except TimeoutError:
            return None

    async def _fetch_and_cache(
        self,
        key: tuple[float, float, float, float],
        min_lat: float,
        min_lon: float,
        max_lat: float,
        max_lon: float,
    ) -> list[LargeBuilding] | None:
        try:
            result = await self._fetch_remote(min_lat, min_lon, max_lat, max_lon)
            if result is not None:
                self._cache[key] = (time.monotonic(), result)
                self._failed_until.pop(key, None)
            else:
                self._failed_until[key] = time.monotonic() + 60.0
            return result
        finally:
            self._tasks.pop(key, None)

    async def _fetch_remote(
        self,
        min_lat: float,
        min_lon: float,
        max_lat: float,
        max_lon: float,
    ) -> list[LargeBuilding] | None:
        bbox = f"{min_lat},{min_lon},{max_lat},{max_lon}"
        query = (
            f"[out:json][timeout:{self._s.overpass_timeout}];"
            "("
            f'way["building"~"^({_BANGUNAN_BESAR_RE})$"]({bbox});'
            f'way["building"]["building:levels"~"^([0-9]+([.,][0-9]+)?)$"]({bbox});'
            f'way["building"]["height"~"^([0-9]+([.,][0-9]+)?)( m)?$"]({bbox});'
            ");"
            "out tags center;"
        )
        urls = [self._s.overpass_url]
        if self._s.overpass_fallback_url:
            urls.append(self._s.overpass_fallback_url)

        payload: dict | None = None
        for url in urls:
            try:
                async with httpx.AsyncClient(timeout=self._s.overpass_timeout + 5) as client:
                    resp = await client.post(
                        url,
                        data={"data": query},
                        headers={
                            "User-Agent": "Rutantara/1.0 (safe-routing)",
                            "Accept": "application/json",
                        },
                    )
                    resp.raise_for_status()
                    payload = resp.json()
                break
            except (httpx.HTTPError, ValueError) as exc:
                log.warning("overpass_error", url=url, error=str(exc))

        if payload is None:
            return None
        if payload.get("remark"):
            log.warning("overpass_remark", remark=str(payload["remark"])[:240])
        return _buildings_from_payload(payload, self._s)
