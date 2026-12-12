"""Elevasi dari tile SRTM lokal (rasterio) + cadangan Open-Elevation."""

from __future__ import annotations

from pathlib import Path

import httpx

from app.config.logging_conf import get_logger
from app.config.settings import get_settings

log = get_logger(__name__)

_OPEN_ELEVATION_URL = "https://api.open-elevation.com/api/v1/lookup"


def get_elevation_local(lon: float, lat: float) -> float | None:
    """Baca elevasi dari raster DEM lokal bila tersedia."""
    try:
        import rasterio  # type: ignore
    except ImportError:
        return None
    dem_dir = Path(get_settings().dem_path)
    if not dem_dir.is_absolute():
        from app.config.settings import BACKEND_DIR

        dem_dir = BACKEND_DIR / _strip_backend(get_settings().dem_path)
    # Cari file tif pertama
    tif = next(dem_dir.glob("*.tif"), None) if dem_dir.exists() else None
    if tif is None:
        return None
    try:
        with rasterio.open(tif) as src:
            row, col = src.index(lon, lat)
            value = src.read(1, window=((row, row + 1), (col, col + 1)))[0][0]
            nodata = src.nodata
            if nodata is not None and value == nodata:
                return None
            return float(value)
    except Exception:  # noqa: BLE001
        return None


async def get_elevation_online(lon: float, lat: float) -> float | None:
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.get(
                _OPEN_ELEVATION_URL, params={"locations": f"{lat},{lon}"}
            )
            resp.raise_for_status()
            data = resp.json()
            results = data.get("results") or []
            if results:
                return float(results[0]["elevation"])
    except Exception:  # noqa: BLE001
        return None
    return None


async def get_elevation(lon: float, lat: float, allow_online: bool = False) -> float | None:
    local = get_elevation_local(lon, lat)
    if local is not None:
        return local
    if allow_online:
        return await get_elevation_online(lon, lat)
    return None


def _strip_backend(path: str) -> str:
    return path[len("backend/") :] if path.startswith("backend/") else path
