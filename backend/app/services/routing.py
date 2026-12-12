"""Layanan routing lokal: kandidat aktif, tipe tepat, dan jalan terverifikasi secara geometris."""
from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy.ext.asyncio import AsyncSession

from app.config.settings import get_settings
from app.domain.geo.polygon import inside_zona_tsunami
from app.domain.routing.engine import RouteOption, RoutingEngine
from app.domain.routing.hazard_filter import endpoint_is_safe_target
from app.domain.routing.locality import LocalScope, make_scope
from app.domain.routing.multimodal import is_valid_mode
from app.domain.routing.safe_zone import SafePoint, rank_candidates
from app.repositories.geo import TitikAmanRepository

OPEN_AREA_JENIS = {"titik_kumpul", "tanah_tinggi"}
TSUNAMI_JENIS = {"shelter", "tanah_tinggi", "titik_kumpul"}


@dataclass
class RouteSearch:
    routes: list[RouteOption] = field(default_factory=list)
    status: str = "tidak_ada_rute"
    pesan: str = ""
    radius_km: float = 0.0
    wilayah: str | None = None
    jumlah_kandidat: int = 0


class RoutingService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.titik_repo = TitikAmanRepository(session)
        self.engine = RoutingEngine()
        self._s = get_settings()

    def _eligible(self, row) -> bool:
        source = (row.sumber or "").strip().lower()
        if source in {"demo", "contoh", "sample"}:
            return self._s.route_allow_demo_points
        # Admin-entered points or official imports; generic OSM POIs are not
        # automatically evacuation destinations. Reviewed imports carry metadata.
        return source in {"manual", "bnpb", "bpbd", "bmkg", "pemerintah"} or bool(
            isinstance(row.meta, dict) and row.meta.get("terverifikasi") is True)

    async def _local_points(self, scope: LocalScope, jenis_set: set[str] | None = None) -> list[SafePoint]:
        if not scope.available:
            return []
        rows = await self.titik_repo.nearby_active(scope.origin[1], scope.origin[0], scope.radius_m / 1000)
        return [SafePoint(id=t.id, nama=t.nama, jenis=t.jenis, lat=t.lat, lon=t.lon,
                          elevasi_m=t.elevasi_m, kapasitas=t.kapasitas, alamat=t.alamat, wilayah=t.wilayah)
                for t in rows if self._eligible(t) and (jenis_set is None or t.jenis in jenis_set)
                and scope.contains((t.lon, t.lat))]

    async def candidates(self, lat: float, lon: float, jenis: str | None = None,
                         limit: int = 25, jenis_set: set[str] | None = None,
                         mode: str = "foot", tsunami_mode: bool = False,
                         scope: LocalScope | None = None) -> list[SafePoint]:
        scope = scope or make_scope((lon, lat), mode, tsunami_mode)
        if jenis:
            jenis_set = {jenis} if jenis_set is None else jenis_set & {jenis}
        points = await self._local_points(scope, jenis_set)
        if tsunami_mode:
            points = [p for p in points if endpoint_is_safe_target(p.lon, p.lat)]
        return [p for p, _ in rank_candidates(lat, lon, points, limit=limit, tsunami_mode=tsunami_mode)]

    async def search(self, from_lat: float, from_lon: float, mode: str = "foot",
                     jenis: str | None = None, tsunami_mode: bool = False) -> RouteSearch:
        if not is_valid_mode(mode):
            return RouteSearch(status="mode_tidak_valid", pesan="Mode transportasi tidak valid.")
        scope = make_scope((from_lon, from_lat), mode, tsunami_mode)
        result = RouteSearch(radius_km=scope.radius_m / 1000, wilayah=scope.boundary_name)
        if not scope.available:
            result.status = "wilayah_tidak_tersedia"
            result.pesan = "Lokasi berada di luar cakupan batas administrasi atau data batas belum tersedia."
            return result
        allowed = TSUNAMI_JENIS if tsunami_mode else (None if jenis else OPEN_AREA_JENIS)
        candidates = await self.candidates(from_lat, from_lon, jenis=jenis, jenis_set=allowed,
                                           limit=self._s.route_candidate_limit, mode=mode,
                                           tsunami_mode=tsunami_mode, scope=scope)
        result.jumlah_kandidat = len(candidates)
        if not candidates:
            result.status = "tidak_ada_titik"
            result.pesan = (f"Tidak ada titik evakuasi terdaftar sesuai jenis pilihan dalam radius {result.radius_km:g} km. "
                            "Lokasi tidak akan diperluas ke daerah lain. Ikuti rambu/petugas setempat; hubungi pengelola untuk melengkapi data titik lokal.")
            return result
        if not self._s.osrm_enabled or not self.engine.osrm.url_for(mode):
            result.status = "routing_tidak_tersedia"
            result.pesan = "Mesin rute untuk mode ini belum aktif. Tidak ada jalur jalan yang dapat ditampilkan."
            return result
        result.routes = await self.engine.compute_routes(from_lat, from_lon, candidates, mode=mode,
                                                        tsunami_mode=tsunami_mode, avoid_buildings=not tsunami_mode,
                                                        scope=scope)
        if result.routes:
            result.status = "ok"
            result.pesan = "Rute jalan lokal ditemukan. Kondisi jalan dan titik evakuasi saat bencana belum dipastikan."
        else:
            result.status = "tidak_ada_rute"
            result.pesan = "Titik lokal tersedia, tetapi tidak ada jalur yang lolos validasi atau mesin rute tidak merespons. Tidak ditampilkan garis lurus. Ikuti jalur evakuasi resmi."
        return result

    async def rute_aman(self, from_lat: float, from_lon: float, mode: str = "foot",
                        jenis: str | None = None, tsunami_mode: bool = False) -> list[RouteOption]:
        return (await self.search(from_lat, from_lon, mode, jenis, tsunami_mode)).routes

    async def terdekat(self, lat: float, lon: float, jenis: str | None = None,
                       limit: int = 10) -> list[tuple[SafePoint, float]]:
        scope = make_scope((lon, lat), "foot")
        points = await self._local_points(scope, {jenis} if jenis else None)
        return rank_candidates(lat, lon, points, limit=limit)

    def is_zona_tsunami(self, lon: float, lat: float) -> bool:
        return inside_zona_tsunami(lon, lat)
