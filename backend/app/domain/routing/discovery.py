"""Find explicitly tagged OSM emergency assembly points for ADMIN REVIEW ONLY."""
from __future__ import annotations

import httpx

from app.config.settings import get_settings
from app.domain.routing.locality import distance_m, valid_coord


def parse_discovery(payload: dict, lat: float, lon: float, radius_m: int) -> list[dict]:
    found = []
    seen = set()
    for item in payload.get("elements", []):
        tags = item.get("tags") or {}
        kind = tags.get("emergency")
        # Generic parks, schools, buildings and hospitals are not safe-point evidence.
        if kind not in {"assembly_point", "evacuation_center"}:
            continue
        center = item if item.get("type") == "node" else item.get("center") or {}
        try:
            y, x = float(center["lat"]), float(center["lon"])
        except (TypeError, ValueError, KeyError):
            continue
        if not valid_coord(x, y):
            continue
        dist = distance_m((lon, lat), (x, y))
        if dist > radius_m:
            continue
        key = (round(y, 6), round(x, 6), kind)
        if key in seen:
            continue
        seen.add(key)
        found.append({"nama": tags.get("name") or ("Titik kumpul OSM" if kind == "assembly_point" else "Pusat evakuasi OSM"),
                      "jenis": "titik_kumpul" if kind == "assembly_point" else "shelter",
                      "lat": y, "lon": x, "jarak_m": round(dist, 1),
                      "osm_id": f"{item.get('type')}/{item.get('id')}", "terverifikasi": False})
    return sorted(found, key=lambda item: item["jarak_m"])[:50]


async def discover_points(lat: float, lon: float, radius_m: int = 2000) -> list[dict] | None:
    if not valid_coord(lon, lat) or not 100 <= radius_m <= 5000:
        return None
    s = get_settings()
    if not s.overpass_enabled:
        return None
    query = (f'[out:json][timeout:12];nwr["emergency"~"^(assembly_point|evacuation_center)$"]'
             f'(around:{radius_m},{lat},{lon});out center;')
    urls = list(dict.fromkeys(url for url in [s.overpass_url, s.overpass_fallback_url] if url))
    async with httpx.AsyncClient(timeout=15) as client:
        for url in urls:
            try:
                resp = await client.post(url, data={"data": query}, headers={"User-Agent": "Rutantara/1.0 (admin-review)"})
                resp.raise_for_status()
                payload = resp.json()
                if isinstance(payload, dict) and isinstance(payload.get("elements"), list) and not payload.get("remark"):
                    return parse_discovery(payload, lat, lon, radius_m)
            except (httpx.HTTPError, ValueError):
                continue
    return None
