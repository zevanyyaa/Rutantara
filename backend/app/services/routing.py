"""Layanan routing lokal: kandidat aktif, tipe tepat, dan jalan terverifikasi secara geometris."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field

from sqlalchemy.ext.asyncio import AsyncSession

from app.config.logging_conf import get_logger
from app.config.settings import get_settings
from app.domain.geo.polygon import inside_zona_tsunami
from app.domain.routing.engine import RouteOption, RoutingEngine
from app.domain.routing.hazard_filter import endpoint_is_safe_target
from app.domain.routing.locality import LocalScope, make_scope
from app.domain.routing.multimodal import is_valid_mode
from app.domain.routing.open_area import analyse_areas, get_open_area_fetcher
from app.domain.routing.safe_zone import SafePoint, rank_candidates
from app.domain.routing.walk_route import get_walk_router
from app.repositories.geo import TitikAmanRepository

log = get_logger(__name__)

OPEN_AREA_JENIS = {"titik_kumpul", "tanah_tinggi"}
TSUNAMI_JENIS = {"shelter", "tanah_tinggi", "titik_kumpul"}

DISCLAIMER_OPEN_AREA = (
    "Hasil hanya estimasi dari data OpenStreetMap dan tidak menjamin keselamatan. "
    "Data bangunan bisa tidak lengkap. Ikuti arahan BMKG/BPBD dan petugas di lapangan."
)


@dataclass
class RouteSearch:
    routes: list[RouteOption] = field(default_factory=list)
    status: str = "tidak_ada_rute"
    pesan: str = ""
    radius_km: float = 0.0
    wilayah: str | None = None
    jumlah_kandidat: int = 0


@dataclass
class OpenAreaRoute:
    """Satu ruang terbuka + rute jalan kaki menuju ke sana."""

    area: object  # OpenArea
    jarak_m: float = 0.0
    durasi_detik: float = 0.0
    geometri: dict | None = None
    petunjuk: list[str] = field(default_factory=list)
    sumber: str = "osm_lokal"
    skor: float = 0.0
    risiko: str = "rendah"


@dataclass
class OpenAreaSearch:
    """Hasil pencarian ruang terbuka terdekat saat gempa."""

    lokasi: list[OpenAreaRoute] = field(default_factory=list)
    status: str = "tidak_ada_lokasi"
    pesan: str = ""
    radius_m: int = 800
    jumlah_kandidat: int = 0
    disclaimer: str = DISCLAIMER_OPEN_AREA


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

    async def search_open_area(self, from_lat: float, from_lon: float) -> OpenAreaSearch:
        """Cari ruang terbuka terdekat yang jauh dari bangunan tinggi + rute kaki.

        Alur: ambil data OSM (bangunan/ruang terbuka/penalti) -> nilai tiap
        ruang terbuka (luas, jarak ke bangunan tinggi, aturan 1,5x tinggi,
        penalti jembatan/listrik) -> ambil top-N -> hitung rute jalan kaki.
        """
        s = self._s
        radius = int(s.open_area_radius_m)
        result = OpenAreaSearch(radius_m=radius)
        if not (s.open_area_osm_enabled and s.overpass_enabled):
            result.status = "osm_nonaktif"
            result.pesan = ("Pencarian ruang terbuka berbasis OpenStreetMap dinonaktifkan "
                            "pada server ini. Ikuti rambu dan arahan petugas.")
            return result

        try:
            data = await get_open_area_fetcher().fetch(from_lat, from_lon)
        except Exception as exc:  # noqa: BLE001 - kegagalan jaringan OSM
            log.warning("open_area_fetch_gagal", error=type(exc).__name__)
            data = None
        if data is None:
            result.status = "osm_tidak_tersedia"
            result.pesan = ("Data OpenStreetMap tidak dapat diambil saat ini. "
                            "Jangan menganggap area di sekitar aman; ikuti arahan petugas.")
            return result

        areas = analyse_areas(
            user_lat=from_lat,
            user_lon=from_lon,
            areas=data.get("areas") or [],
            buildings=data.get("buildings") or [],
            penalties=data.get("penalties") or [],
            settings=s,
            top_n=s.open_area_top_n,
        )
        result.jumlah_kandidat = len(areas)
        if not areas:
            result.status = "tidak_ada_lokasi"
            result.pesan = (f"Tidak ada ruang terbuka yang memenuhi kriteria dalam radius "
                            f"{radius} m. Bergeraklah ke area lapang terdekat dan jauhi "
                            "gedung tinggi, kaca, dan tiang listrik.")
            return result

        # Rute jalan kaki untuk tiap lokasi teratas (paralel, toleran kegagalan).
        router = get_walk_router()
        roads = data.get("roads") or []

        async def build(area) -> OpenAreaRoute:
            item = OpenAreaRoute(area=area, skor=area.skor,
                                 risiko="rendah" if area.aman else "sedang")
            try:
                walk = await router.route(from_lat, from_lon, area.lat, area.lon, roads)
            except Exception as exc:  # noqa: BLE001
                log.warning("walk_route_gagal", error=type(exc).__name__)
                walk = None
            if walk is not None:
                item.jarak_m = walk.jarak_m
                item.durasi_detik = walk.durasi_detik
                item.geometri = walk.geometri
                item.petunjuk = walk.petunjuk
                item.sumber = walk.sumber
            else:
                # Tetap tampilkan titiknya, tanpa garis rute palsu.
                item.petunjuk = [
                    "Rute jalan tidak tersedia untuk lokasi ini. Titik tetap ditampilkan "
                    "sebagai area terbuka terdekat; jangan menebak jalur."
                ]
                item.sumber = "tanpa_rute"
            return item

        hasil = await asyncio.gather(*[build(a) for a in areas], return_exceptions=True)
        lokasi = [h for h in hasil if isinstance(h, OpenAreaRoute)]
        if not lokasi:
            result.status = "tidak_ada_rute"
            result.pesan = ("Ruang terbuka ditemukan, tetapi rute jalan kaki tidak dapat "
                            "dihitung. Bergeraklah ke area lapang terdekat dengan hati-hati.")
            return result

        result.lokasi = sorted(lokasi, key=lambda x: (not x.area.aman, -x.skor, x.jarak_m or 1e9))[: s.open_area_top_n]
        punya_rute = any(x.geometri for x in result.lokasi)
        result.status = "ok" if punya_rute else "sebagian"
        result.pesan = ("Lokasi ruang terbuka terdekat beserta estimasi rute jalan kaki. "
                        + DISCLAIMER_OPEN_AREA)
        return result

    async def terdekat(self, lat: float, lon: float, jenis: str | None = None,
                       limit: int = 10) -> list[tuple[SafePoint, float]]:
        scope = make_scope((lon, lat), "foot")
        points = await self._local_points(scope, {jenis} if jenis else None)
        return rank_candidates(lat, lon, points, limit=limit)

    def is_zona_tsunami(self, lon: float, lat: float) -> bool:
        return inside_zona_tsunami(lon, lat)
