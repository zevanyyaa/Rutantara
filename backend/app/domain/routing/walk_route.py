"""Rute jalan kaki dari data OSM, dengan graph yang dibangun lokal.

Data jalan diambil bersama query fitur (bangunan, ruang terbuka, penalti) dan
di-cache bersama, sehingga tidak perlu mengunduh graph OSM terpisah. Graph
dibangun dari simpul-simpul jalan memakai NetworkX, di-cache di memori per
wilayah, lalu rute terpendek dihitung dengan Dijkstra.

Semua hasil adalah estimasi, bukan jaminan keselamatan.
"""

from __future__ import annotations

import asyncio
import math
import time
from dataclasses import dataclass, field
from typing import Any

from app.config.logging_conf import get_logger
from app.config.settings import get_settings

log = get_logger(__name__)

# Kecepatan jalan kaki rata-rata (m/s) untuk estimasi waktu.
WALK_SPEED_MPS = 1.35
# Pembulatan koordinat (derajat) untuk menyamakan simpul jalan yang sama.
# 7 desimal ~ 1 cm, cukup untuk menyambung jalan yang berbagi ujung.
_NODE_PRECISION = 7
# Batas simpul graph agar tidak meledak pada area sangat padat.
_MAX_NODES = 60000
# Cache graph di memori: (grid_key) -> (waktu, graph)
_MEMO_TTL_SECONDS = 3600.0
_MAX_MEMO = 24


@dataclass
class WalkRoute:
    """Hasil satu rute jalan kaki."""

    jarak_m: float
    durasi_detik: float
    geometri: dict | None
    petunjuk: list[str] = field(default_factory=list)
    sumber: str = "osm_lokal"


def _haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6_371_000.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    h = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2
    )
    return 2 * r * math.asin(math.sqrt(min(1.0, max(0.0, h))))


def _node_key(lon: float, lat: float) -> tuple[float, float]:
    """Kunci simpul: koordinat dibulatkan supaya jalan berbagi ujung tersambung."""
    return (round(lon, _NODE_PRECISION), round(lat, _NODE_PRECISION))


def build_walk_graph(roads: list[list[tuple[float, float]]]) -> Any | None:
    """Bangun graph jalan kaki dari daftar polyline jalan (lon, lat).

    Setiap ruas jalan menjadi sisi graph berbobot panjang meter. Titik jalan
    yang berimpit disatukan lewat pembulatan koordinat.
    """
    if not roads:
        return None
    try:
        import networkx as nx
    except ImportError:  # pragma: no cover
        log.warning("networkx_tidak_ada")
        return None

    graph = nx.Graph()
    added = 0
    for line in roads:
        if not line or len(line) < 2:
            continue
        for (lon1, lat1), (lon2, lat2) in zip(line, line[1:], strict=False):
            if lon1 == lon2 and lat1 == lat2:
                continue
            a = _node_key(lon1, lat1)
            b = _node_key(lon2, lat2)
            if a == b:
                continue
            panjang = _haversine_m(lat1, lon1, lat2, lon2)
            if panjang <= 0:
                continue
            # Simpan sisi terpendek bila ada jalan kembar.
            if graph.has_edge(a, b) and graph[a][b].get("length", math.inf) <= panjang:
                continue
            graph.add_edge(a, b, length=panjang)
            added += 1
            if added > _MAX_NODES:
                log.warning("graph_jalan_melebihi_batas", batas=_MAX_NODES)
                return graph if graph.number_of_nodes() else None
    return graph if graph.number_of_nodes() else None


def _nearest_node(graph: Any, lat: float, lon: float) -> Any | None:
    """Simpul graph terdekat dari titik (lat, lon) dalam jarak maksimum 120 m.

    Simpul graph adalah tuple (lon, lat) hasil pembulatan koordinat.
    """
    best = None
    best_d = math.inf
    for node in graph.nodes():
        try:
            nlon, nlat = node[0], node[1]
        except (TypeError, IndexError):
            continue
        d = _haversine_m(lat, lon, nlat, nlon)
        if d < best_d:
            best_d = d
            best = node
    if best is None or best_d > 120.0:
        return None
    return best


def route_on_graph(
    graph: Any,
    from_lat: float,
    from_lon: float,
    to_lat: float,
    to_lon: float,
) -> tuple[float, float, dict] | None:
    """Rute terpendek pada graph: (jarak_m, durasi_s, geojson)."""
    if graph is None or graph.number_of_nodes() == 0:
        return None
    try:
        import networkx as nx
    except ImportError:  # pragma: no cover
        return None

    orig = _nearest_node(graph, from_lat, from_lon)
    dest = _nearest_node(graph, to_lat, to_lon)
    if orig is None or dest is None:
        return None
    try:
        path = nx.shortest_path(graph, orig, dest, weight="length")
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        return None
    if not path or len(path) < 2:
        return None

    coords: list[list[float]] = []
    jarak = 0.0
    for u, v in zip(path, path[1:], strict=False):
        data = graph.get_edge_data(u, v) or {}
        jarak += float(data.get("length") or 0.0)
        if not coords:
            coords.append([u[0], u[1]])
        coords.append([v[0], v[1]])

    # Sambungkan titik awal & tujuan ke jalan terdekat.
    offset = _haversine_m(from_lat, from_lon, coords[0][1], coords[0][0])
    offset += _haversine_m(to_lat, to_lon, coords[-1][1], coords[-1][0])
    total = jarak + offset
    durasi = total / WALK_SPEED_MPS
    return (round(total, 1), round(durasi, 1), {"type": "LineString", "coordinates": coords})


class WalkRouter:
    """Router jalan kaki berbasis graph lokal dari data OSM yang sama."""

    def __init__(self, settings: Any | None = None) -> None:
        self._s = settings or get_settings()
        self._memo: dict[tuple[float, float], tuple[float, Any]] = {}

    def graph_for(self, roads: list[list[tuple[float, float]]],
                  lat: float, lon: float) -> Any | None:
        """Graph jalan kaki untuk area tertentu (dibangun dari data OSM)."""
        # Same key as the OSM fetch cache: a graph only serves the roads it was built from.
        from app.domain.routing.open_area import osm_tile

        key = osm_tile(lat, lon)
        cached = self._memo.get(key)
        if cached and time.monotonic() - cached[0] < _MEMO_TTL_SECONDS:
            return cached[1]
        graph = build_walk_graph(roads)
        if graph is not None:
            self._memo[key] = (time.monotonic(), graph)
            while len(self._memo) > _MAX_MEMO:
                self._memo.pop(next(iter(self._memo)))
        return graph

    async def route(
        self,
        from_lat: float,
        from_lon: float,
        to_lat: float,
        to_lon: float,
        roads: list[list[tuple[float, float]]] | None = None,
    ) -> WalkRoute | None:
        """Rute jalan kaki dari pengguna ke tujuan, atau None bila tidak ada."""
        if not roads:
            return None
        # Build graph di thread agar tidak memblokir event loop.
        graph = await asyncio.to_thread(self.graph_for, roads, from_lat, from_lon)
        if graph is None:
            return None
        result = await asyncio.to_thread(
            route_on_graph, graph, from_lat, from_lon, to_lat, to_lon
        )
        if result is None:
            return None
        jarak, durasi, geojson = result
        menit = max(1, round(durasi / 60))
        petunjuk = [
            "Estimasi dari data OpenStreetMap; kondisi jalan saat gempa belum terverifikasi.",
            f"Jarak {jarak:.0f} m, perkiraan {menit} menit jalan kaki.",
        ]
        return WalkRoute(jarak_m=jarak, durasi_detik=durasi, geometri=geojson, petunjuk=petunjuk)


_walk_router: WalkRouter | None = None


def get_walk_router() -> WalkRouter:
    """Router proses-tunggal agar cache graph dipakai bersama."""
    global _walk_router
    if _walk_router is None:
        _walk_router = WalkRouter()
    return _walk_router
