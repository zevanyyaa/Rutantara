"""Routing jalan lokal: shortlist, validasi geometri, lalu ranking risiko dan waktu."""
from __future__ import annotations

import asyncio
import math
from dataclasses import dataclass

import httpx

from app.config.logging_conf import get_logger
from app.config.settings import get_settings
from app.domain.routing.buildings import OverpassBuildingClient, route_building_exposure
from app.domain.routing.hazard_filter import endpoint_is_safe_target, risk_label
from app.domain.routing.locality import LocalScope, make_scope
from app.domain.routing.multimodal import osrm_profile
from app.domain.routing.safe_zone import SafePoint, rank_candidates
from app.domain.routing.scoring import RouteCandidate, score_route
from app.domain.routing.validation import ValidatedRoute, route_hazard_risk, validate_route

log = get_logger(__name__)


@dataclass
class RouteOption:
    tujuan: SafePoint
    jarak_m: float
    durasi_detik: float
    geometri: dict | None
    mode: str
    sumber: str
    skor: float
    risiko: str
    petunjuk: list[str]


class OSRMClient:
    """Each transport mode must use its own preprocessed OSRM road graph."""

    def __init__(self) -> None:
        self._s = get_settings()

    def url_for(self, mode: str) -> str | None:
        if mode not in {"foot", "bike", "car"}:
            return None
        configured = getattr(self._s, f"osrm_{mode}_url", "").strip()
        if configured:
            return configured
        if mode == self._s.osrm_default_profile:
            return self._s.osrm_url.strip() or None
        return None

    async def _get(self, path: str, mode: str) -> dict | None:
        base = self.url_for(mode)
        if not base:
            return None
        try:
            async with httpx.AsyncClient(timeout=self._s.osrm_timeout) as client:
                resp = await client.get(f"{base.rstrip('/')}/{path}")
                if resp.status_code != 200:
                    log.warning("osrm_bad_status", mode=mode, status=resp.status_code)
                    return None
                data = resp.json()
                return data if isinstance(data, dict) and data.get("code") == "Ok" else None
        except (httpx.HTTPError, ValueError) as exc:
            # Do not log URLs/errors containing the user's coordinates.
            log.warning("osrm_error", mode=mode, error=type(exc).__name__)
            return None

    def _radii(self, count: int) -> str:
        return ";".join([str(self._s.route_snap_max_m)] * count)

    async def table(self, mode: str, source: tuple[float, float],
                    destinations: list[tuple[float, float]]) -> list[tuple[float, float] | None] | None:
        if not destinations:
            return None
        coords = [source, *destinations]
        traj = ";".join(f"{lon},{lat}" for lon, lat in coords)
        dest_idx = ";".join(str(i) for i in range(1, len(coords)))
        path = (f"table/v1/{osrm_profile(mode)}/{traj}?sources=0&destinations={dest_idx}"
                f"&annotations=duration,distance&radiuses={self._radii(len(coords))}")
        data = await self._get(path, mode)
        if not data:
            return None
        try:
            durations, distances = data["durations"][0], data["distances"][0]
            if len(durations) != len(destinations) or len(distances) != len(destinations):
                return None
            result = []
            # Matrix columns already correspond to destinations[0..N-1], not 1..N.
            for dur, dist in zip(durations, distances, strict=True):
                if (dur is None or dist is None or not math.isfinite(float(dur))
                        or not math.isfinite(float(dist)) or float(dur) < 0 or float(dist) < 0):
                    result.append(None)
                else:
                    result.append((float(dur), float(dist)))
            return result
        except (KeyError, IndexError, ValueError, TypeError):
            return None

    async def route(self, mode: str, source: tuple[float, float], dest: tuple[float, float],
                    alternatives: int = 2) -> dict | None:
        alt = str(min(alternatives, 3)) if alternatives > 0 else "false"
        path = (f"route/v1/{osrm_profile(mode)}/{source[0]},{source[1]};{dest[0]},{dest[1]}"
                f"?overview=full&geometries=geojson&steps=true&alternatives={alt}"
                f"&radiuses={self._radii(2)}")
        return await self._get(path, mode)


def _parse_instructions(route: dict) -> list[str]:
    out = []
    labels = {"depart": "Mulai", "turn": "Belok", "arrive": "Tiba", "continue": "Lanjut",
              "merge": "Gabung", "fork": "Percabangan", "roundabout": "Bundaran"}
    directions = {"left": "kiri", "right": "kanan", "slight left": "agak kiri",
                  "slight right": "agak kanan", "sharp left": "tajam kiri",
                  "sharp right": "tajam kanan", "straight": "lurus", "uturn": "putar balik"}
    for leg in route.get("legs") or []:
        for step in leg.get("steps") or []:
            maneuver = step.get("maneuver") or {}
            label = labels.get(maneuver.get("type"), "Ikuti jalan")
            direction = directions.get(maneuver.get("modifier"), "")
            if maneuver.get("type") in {"depart", "arrive"}:
                direction = ""
            name = step.get("name") or "jalan"
            out.append(f"{label} {direction} ke {name} ({round(step.get('distance') or 0)} m)".replace("  ", " "))
    return out


class RoutingEngine:
    def __init__(self, osrm: OSRMClient | None = None, overpass: OverpassBuildingClient | None = None):
        self.osrm = osrm or OSRMClient()
        self.overpass = overpass or OverpassBuildingClient()
        self._s = get_settings()

    async def compute_routes(self, from_lat: float, from_lon: float, candidates: list[SafePoint],
                             mode: str = "foot", tsunami_mode: bool = False,
                             max_alternatives: int | None = None, avoid_buildings: bool = False,
                             scope: LocalScope | None = None) -> list[RouteOption]:
        """Return only validated road routes, never a straight-line navigation fallback."""
        if not candidates or not self._s.osrm_enabled:
            return []
        source = (from_lon, from_lat)
        scope = scope or make_scope(source, mode, tsunami_mode)
        candidates = [p for p in candidates if scope.contains((p.lon, p.lat))
                      and (not tsunami_mode or endpoint_is_safe_target(p.lon, p.lat))]
        candidates = [p for p, _ in rank_candidates(from_lat, from_lon, candidates,
                      limit=max(1, self._s.route_candidate_limit), tsunami_mode=tsunami_mode)]
        if not candidates:
            return []
        count = 1 + max(0, max_alternatives if max_alternatives is not None else self._s.route_max_alternatives)
        # Matrix is an optimization, not a requirement: a failed matrix may be caused
        # by one unsnappable point. Probe routes individually in bounded parallel batches.
        deadline = asyncio.get_running_loop().time() + max(1.0, self._s.route_search_timeout)
        try:
            table = await asyncio.wait_for(self.osrm.table(mode, source, [(p.lon, p.lat) for p in candidates]),
                                           timeout=min(self._s.osrm_timeout, max(1.0, self._s.route_search_timeout / 3)))
        except TimeoutError:
            table = None
        if table is not None and len(table) == len(candidates):
            ranked = [(p, result) for p, result in zip(candidates, table, strict=True) if result is not None]
            # Reject known unreachable columns; prefer travel time rather than capacity at shortlist stage.
            ranked = [(p, result) for p, result in ranked if result[1] <= scope.radius_m * self._s.route_max_road_factor]
            ranked.sort(key=lambda item: (item[1][0], item[1][1], item[0].id))
            candidates = [p for p, _ in ranked]
        if not candidates:
            return []

        async def fetch(p: SafePoint) -> list[tuple[SafePoint, dict, ValidatedRoute, float]]:
            payload = await self.osrm.route(mode, source, (p.lon, p.lat), alternatives=3)
            if not isinstance(payload, dict):
                return []
            validated = []
            for route in payload.get("routes") or []:
                v = validate_route(route, scope, (p.lon, p.lat), tsunami_mode)
                if v is not None:
                    risk = route_hazard_risk([source, *v.coords, (p.lon, p.lat)], tsunami_mode)
                    validated.append((p, route, v, risk))
            return validated

        all_valid = []
        parallel = max(1, min(8, self._s.route_parallel_requests))
        for i in range(0, len(candidates), parallel):
            remaining = deadline - asyncio.get_running_loop().time()
            if remaining <= 0:
                break
            tasks = [asyncio.create_task(fetch(p)) for p in candidates[i:i + parallel]]
            try:
                done, pending = await asyncio.wait(tasks, timeout=remaining)
                for task in tasks:
                    if task in done:
                        all_valid.extend(task.result())
                for task in pending:
                    task.cancel()
                if pending:
                    await asyncio.gather(*pending, return_exceptions=True)
                    break
            finally:
                unfinished = [task for task in tasks if not task.done()]
                for task in unfinished:
                    task.cancel()
                if unfinished:
                    await asyncio.gather(*unfinished, return_exceptions=True)
            # Evaluate extra destinations, then stop once a useful shortlist exists.
            if len({p.id for p, _, _, _ in all_valid}) >= count + 2:
                break
        if not all_valid:
            return []

        buildings = None
        check_buildings = avoid_buildings and self._s.building_avoid_enabled
        if check_buildings:
            coords = [c for _, _, v, _ in all_valid for c in v.coords]
            pad = (self._s.building_buffer_m + 50) / 100_000
            bbox = (min(c[1] for c in coords) - pad, min(c[0] for c in coords) - pad,
                    max(c[1] for c in coords) + pad, max(c[0] for c in coords) + pad)
            try:
                buildings = await asyncio.wait_for(self.overpass.fetch_large_buildings(
                    *bbox, wait_seconds=self._s.building_prefetch_wait_seconds),
                    timeout=self._s.building_prefetch_wait_seconds + 0.2)
            except TimeoutError:
                pass

        best: dict[int, RouteOption] = {}
        for p, route, v, risk in all_valid:
            instructions = ["Estimasi berdasarkan peta; kondisi jalan saat bencana belum terverifikasi. Ikuti petugas dan rambu evakuasi."]
            if check_buildings:
                if buildings is None:
                    instructions.append("Data gedung tidak tersedia. Jauhi gedung tinggi, kaca dan tiang listrik.")
                else:
                    exposure = route_building_exposure(v.geometry, buildings, self._s.building_buffer_m)
                    risk = min(1.0, risk + 0.5 * exposure.score)
                    instructions.append(f"{exposure.count} gedung besar terpetakan dekat jalur; data OSM bisa tidak lengkap.")
            if v.start_offset > 10 or v.end_offset > 10:
                instructions.append(f"Akses dari pin ke jalan belum terverifikasi (awal {v.start_offset:.0f} m, tujuan {v.end_offset:.0f} m). Jangan menerobos penghalang.")
            instructions.extend(_parse_instructions(route))
            score = score_route(RouteCandidate(p.id, v.duration, v.distance, risk, p.kapasitas, mode, p.elevasi_m), tsunami_mode)
            opt = RouteOption(p, round(v.distance, 1), round(v.duration, 1), v.geometry, mode, "osrm", score, risk_label(risk), instructions)
            previous = best.get(p.id)
            if previous is None or (opt.skor, -opt.durasi_detik, -opt.jarak_m) > (previous.skor, -previous.durasi_detik, -previous.jarak_m):
                best[p.id] = opt
        return sorted(best.values(), key=lambda r: (-r.skor, r.durasi_detik, r.jarak_m, r.tujuan.id))[:count]
