"""Ruang terbuka OSM untuk evakuasi gempa.

Mencari ruang terbuka (taman, lapangan, taman bermain, lahan rumput, parkir,
alun-alun) di sekitar pengguna, lalu menilai keamanannya terhadap bangunan
tinggi di sekitarnya. Semua angka adalah estimasi dari data OpenStreetMap dan
tidak menggantikan penilaian lapangan.

Aturan penilaian:
- Bangunan "tinggi" bila tinggi >= 12 m ATAU >= 4 lantai.
- Tinggi tak diketahui -> asumsi 3 m per lantai, default 2 lantai (6 m).
- Ruang terbuka dianggap aman bila jarak ke bangunan tinggi terdekat
  >= 1,5 x tinggi bangunan tersebut (jatuhan puing/robohnya gedung).
- Penalti bila dekat jembatan/flyover atau jalur listrik tegangan tinggi.
"""

from __future__ import annotations

import asyncio
import json
import math
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.config.logging_conf import get_logger
from app.config.settings import get_settings

log = get_logger(__name__)

# Tag OSM yang menandai ruang terbuka layak untuk berlindung dari gempa.
OPEN_AREA_TAGS: dict[str, list[str] | bool] = {
    "leisure": ["park", "pitch", "playground", "common", "recreation_ground", "garden"],
    "landuse": ["grass", "meadow", "village_green", "recreation_ground", "forest"],
    "amenity": ["parking", "square"],
    "place": ["square"],
    "natural": ["grassland", "scrub"],
}

# Jenis ruang terbuka -> label yang ditampilkan ke pengguna.
JENIS_LABEL = {
    "park": "Taman",
    "pitch": "Lapangan",
    "playground": "Taman bermain",
    "common": "Lahan bersama",
    "recreation_ground": "Area rekreasi",
    "garden": "Taman",
    "grass": "Lahan rumput",
    "meadow": "Padang rumput",
    "village_green": "Lahan hijau",
    "forest": "Area hutan terbuka",
    "parking": "Area parkir terbuka",
    "square": "Alun-alun",
    "grassland": "Padang rumput",
    "scrub": "Semak terbuka",
    "open_area": "Ruang terbuka",
}

# Bangunan bertipe ini umumnya bertingkat walau tanpa tag height/levels.
_TIPE_BANGUNAN_TINGGI = {
    "apartments",
    "hotel",
    "office",
    "commercial",
    "mall",
    "retail",
    "hospital",
    "university",
    "school",
    "government",
    "industrial",
    "warehouse",
    "stadium",
    "train_station",
    "airport",
    "dormitory",
}

# Jalan yang bisa dilalui pejalan kaki. Graph jalan kaki dibangun lokal dari
# data ini, sehingga tidak perlu mengunduh graph OSM terpisah (yang lambat).
_JALAN_UNTUK_JALAN_KAKI = {
    "footway",
    "path",
    "pedestrian",
    "living_street",
    "residential",
    "unclassified",
    "service",
    "primary",
    "secondary",
    "tertiary",
    "steps",
    "track",
    "road",
}

_METER_PER_DEG_LAT = 110_540.0
_METER_PER_DEG_LON = 111_320.0
_MAX_CACHE_ENTRIES = 64
# Naikkan bila bentuk data cache berubah (mis. tambahan field).
_CACHE_VERSION = 3
# OSM data is fetched per grid tile (about 550 m) instead of per exact point, so nearby users
# and the prewarm CLI share one cache file. The fetch radius grows by the tile's half diagonal.
_TILE_DEG = 0.005
_TILE_PAD_M = 400


def osm_tile(lat: float, lon: float) -> tuple[float, float]:
    """Pusat petak cache OSM yang memuat titik ini."""
    return (round(round(lat / _TILE_DEG) * _TILE_DEG, 4), round(round(lon / _TILE_DEG) * _TILE_DEG, 4))


@dataclass
class OpenArea:
    """Satu kandidat ruang terbuka beserta hasil penilaiannya."""

    id: str
    lat: float
    lon: float
    jenis: str
    nama: str | None = None
    luas_m2: float = 0.0
    jarak_bangunan_m: float | None = None
    tinggi_bangunan_m: float | None = None
    jarak_aman_m: float | None = None
    aman: bool = False
    penalti: float = 0.0
    alasan_penalti: list[str] = field(default_factory=list)
    skor: float = 0.0
    jarak_user_m: float = 0.0

    def label(self) -> str:
        if self.nama:
            return self.nama
        return JENIS_LABEL.get(self.jenis, "Ruang terbuka")


@dataclass(frozen=True)
class HighBuilding:
    lat: float
    lon: float
    tinggi_m: float
    radius_m: float


@dataclass(frozen=True)
class PenaltyFeature:
    """Jembatan/flyover atau jalur listrik yang menurunkan nilai ruang terbuka."""

    kind: str  # "jembatan" | "listrik"
    lat: float
    lon: float


def _parse_number(value: Any) -> float | None:
    """Ambil angka dari tag OSM seperti '12', '12.5', '12 m', '12,5'."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        try:
            result = float(value)
        except (TypeError, ValueError):
            return None
        return result if math.isfinite(result) and result > 0 else None
    text = str(value).strip().replace(",", ".")
    if not text:
        return None
    try:
        return float(text.split()[0])
    except (IndexError, ValueError):
        return None


def building_height_m(tags: dict, settings: Any) -> float | None:
    """Tinggi bangunan (m) dari tag height/building:levels, dengan asumsi default."""
    height = _parse_number(tags.get("height"))
    if height is not None and height > 0:
        return height
    levels = _parse_number(tags.get("building:levels"))
    if levels is not None and levels > 0:
        return levels * settings.open_area_meter_per_level
    return None


def is_high_building(tags: dict, settings: Any) -> bool:
    """Bangunan dianggap tinggi bila >= ambang meter atau >= ambang lantai."""
    height = _parse_number(tags.get("height"))
    levels = _parse_number(tags.get("building:levels"))
    if height is not None and height >= settings.open_area_high_building_m:
        return True
    if levels is not None and levels >= settings.open_area_high_building_levels:
        return True
    # Tipe bangunan yang secara umum bertingkat (apartemen, hotel, kantor, ...)
    # tetap dihitung tinggi walau tag height/levels tidak diisi.
    tipe = (tags.get("building") or "").strip().lower()
    if tipe in _TIPE_BANGUNAN_TINGGI:
        return True
    return False


def effective_height(tags: dict, settings: Any) -> float:
    """Tinggi efektif untuk aturan 1,5x. Selalu mengembalikan angka > 0."""
    height = building_height_m(tags, settings)
    if height is not None:
        return height
    # Bangunan bertipe tinggi tanpa data: asumsikan ambang lantai tinggi
    # (4 lantai x 3 m = 12 m) agar aturan jarak aman tetap konservatif.
    tipe = (tags.get("building") or "").strip().lower()
    if tipe in _TIPE_BANGUNAN_TINGGI:
        return settings.open_area_high_building_levels * settings.open_area_meter_per_level
    return settings.open_area_default_levels * settings.open_area_meter_per_level


def _radius_bangunan(tinggi_m: float) -> float:
    """Perkiraan radius sebaran puing dari bangunan setinggi itu."""
    return max(4.0, min(60.0, tinggi_m * 0.5))


def _polygon_area_m2(coords: list[tuple[float, float]]) -> float:
    """Luas poligon (m2) memakai proyeksi lokal ekuidistan sederhana."""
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


def _haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6_371_000.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    h = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2
    )
    return 2 * r * math.asin(math.sqrt(min(1.0, max(0.0, h))))


def jarak_ke_poligon_m(lat: float, lon: float, ring: list[tuple[float, float]]) -> float:
    """Jarak titik (lat, lon) ke tepi poligon ring (list lon,lat), dalam meter.

    Titik di dalam poligon mengembalikan 0.
    """
    if len(ring) < 3:
        return math.inf
    lon0, lat0 = ring[0]
    kx = _METER_PER_DEG_LON * math.cos(math.radians(lat0))
    ky = _METER_PER_DEG_LAT
    px, py = (lon - lon0) * kx, (lat - lat0) * ky
    pts = [((lo - lon0) * kx, (la - lat0) * ky) for lo, la in ring]

    # Uji titik di dalam poligon (ray casting).
    inside = False
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        if (y1 > py) != (y2 > py):
            xin = x1 + (py - y1) * (x2 - x1) / (y2 - y1)
            if px < xin:
                inside = not inside
    if inside:
        return 0.0

    # Jarak minimum ke tiap segmen tepi.
    best = math.inf
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        dx, dy = x2 - x1, y2 - y1
        panjang2 = dx * dx + dy * dy
        if panjang2 <= 0:
            d = math.hypot(px - x1, py - y1)
        else:
            t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / panjang2))
            d = math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))
        best = min(best, d)
    return best


def centroid(ring: list[tuple[float, float]]) -> tuple[float, float]:
    """Titik tengah poligon (lat, lon) memakai rata-rata berbobot luas sederhana."""
    if not ring:
        return (0.0, 0.0)
    if len(ring) < 3:
        lon = sum(p[0] for p in ring) / len(ring)
        lat = sum(p[1] for p in ring) / len(ring)
        return (lat, lon)
    lon0, lat0 = ring[0]
    kx = _METER_PER_DEG_LON * math.cos(math.radians(lat0))
    ky = _METER_PER_DEG_LAT
    area = 0.0
    cx = cy = 0.0
    n = len(ring)
    for i in range(n):
        x1, y1 = (ring[i][0] - lon0) * kx, (ring[i][1] - lat0) * ky
        x2, y2 = (ring[(i + 1) % n][0] - lon0) * kx, (ring[(i + 1) % n][1] - lat0) * ky
        cross = x1 * y2 - x2 * y1
        area += cross
        cx += (x1 + x2) * cross
        cy += (y1 + y2) * cross
    area *= 0.5
    if abs(area) < 1e-9:
        lon = sum(p[0] for p in ring) / n
        lat = sum(p[1] for p in ring) / n
        return (lat, lon)
    cx /= 6 * area
    cy /= 6 * area
    return (lat0 + cy / ky, lon0 + cx / kx)


def score_open_area(
    area: OpenArea,
    settings: Any,
    *,
    max_luas_m2: float,
    max_jarak_user_m: float,
) -> float:
    """Skor 0..1 dari luas, keamanan jarak bangunan, dan kedekatan ke pengguna.

    Semua komponen dinormalisasi agar bisa dibandingkan antar kandidat.
    """
    luas = max(0.0, area.luas_m2)
    luas_skor = min(1.0, luas / max_luas_m2) if max_luas_m2 > 0 else 0.0

    # Keamanan: rasio jarak nyata terhadap jarak aman yang disyaratkan.
    if area.jarak_bangunan_m is None or area.jarak_aman_m is None:
        # Tidak ada bangunan tinggi terpetakan -> aman secara data, tapi beri
        # nilai konservatif karena data OSM bisa tidak lengkap.
        safety = 0.65
    else:
        ratio = area.jarak_bangunan_m / area.jarak_aman_m if area.jarak_aman_m > 0 else 0.0
        safety = min(1.0, ratio / 1.5) if area.aman else min(0.45, ratio / 1.5 * 0.45)
        safety = max(0.0, min(1.0, safety))

    kedekatan = 0.0
    if max_jarak_user_m > 0:
        kedekatan = max(0.0, 1.0 - (area.jarak_user_m / max_jarak_user_m))
        kedekatan = min(1.0, kedekatan)

    nilai = 0.40 * safety + 0.30 * luas_skor + 0.30 * kedekatan
    nilai -= area.penalti
    return round(max(0.0, min(1.0, nilai)), 4)


def analyse_areas(
    *,
    user_lat: float,
    user_lon: float,
    areas: list[tuple[str, str | None, list[tuple[float, float]]]],
    buildings: list[HighBuilding],
    penalties: list[PenaltyFeature],
    settings: Any,
    top_n: int | None = None,
) -> list[OpenArea]:
    """Nilai tiap ruang terbuka terhadap bangunan tinggi dan fitur berbahaya.

    `areas` berisi (jenis, nama, ring) dengan ring = [(lon, lat), ...].
    """
    kandidat: list[OpenArea] = []
    for jenis, nama, ring in areas:
        if len(ring) < 3:
            continue
        luas = _polygon_area_m2(ring)
        if luas < settings.open_area_min_m2:
            continue
        clat, clon = centroid(ring)
        jarak_user = _haversine_m(user_lat, user_lon, clat, clon)
        if jarak_user > settings.open_area_radius_m:
            continue

        # Bangunan tinggi terdekat diukur dari tepi ruang terbuka (bukan pusat),
        # karena yang menentukan adalah ruang bebas di dalam area.
        terdekat = None
        terdekat_tinggi = None
        for b in buildings:
            d = jarak_ke_poligon_m(b.lat, b.lon, ring)
            d = max(0.0, d - b.radius_m)
            if terdekat is None or d < terdekat:
                terdekat = d
                terdekat_tinggi = b.tinggi_m

        jarak_aman = None
        aman = True
        if terdekat is not None and terdekat_tinggi is not None:
            jarak_aman = round(settings.open_area_safety_factor * terdekat_tinggi, 1)
            aman = terdekat >= jarak_aman

        penalti = 0.0
        alasan: list[str] = []
        for p in penalties:
            d = _haversine_m(clat, clon, p.lat, p.lon)
            if d > settings.open_area_radius_m:
                continue
            # Penalti menurun terhadap jarak (paling kuat bila sangat dekat).
            bobot = max(0.0, 1.0 - d / settings.open_area_radius_m)
            if p.kind == "jembatan" and d <= 150:
                penalti += settings.open_area_penalty_bridge * bobot
                alasan.append(f"Dekat jembatan/flyover (~{d:.0f} m)")
            elif p.kind == "listrik" and d <= 100:
                penalti += settings.open_area_penalty_powerline * bobot
                alasan.append(f"Dekat jalur listrik (~{d:.0f} m)")
        penalti = round(min(0.6, penalti), 4)

        kandidat.append(
            OpenArea(
                id=f"osm:{clat:.6f}:{clon:.6f}",
                lat=round(clat, 7),
                lon=round(clon, 7),
                jenis=jenis,
                nama=nama,
                luas_m2=round(luas, 1),
                jarak_bangunan_m=round(terdekat, 1) if terdekat is not None else None,
                tinggi_bangunan_m=round(terdekat_tinggi, 1) if terdekat_tinggi is not None else None,
                jarak_aman_m=jarak_aman,
                aman=aman,
                penalti=penalti,
                alasan_penalti=alasan,
                jarak_user_m=round(jarak_user, 1),
            )
        )

    if not kandidat:
        return []
    max_luas = max(a.luas_m2 for a in kandidat) or 1.0
    max_jarak = max(a.jarak_user_m for a in kandidat) or 1.0
    for a in kandidat:
        a.skor = score_open_area(a, settings, max_luas_m2=max_luas, max_jarak_user_m=max_jarak)

    # Urutkan: yang aman dulu, lalu skor tertinggi, lalu paling dekat.
    kandidat.sort(key=lambda a: (not a.aman, -a.skor, a.jarak_user_m))
    return kandidat[: (top_n or settings.open_area_top_n)]


def classify_area_kind(tags: dict) -> str:
    """Tentukan jenis ruang terbuka dari tag OSM (prioritas leisure > amenity > landuse)."""
    leisure = (tags.get("leisure") or "").strip().lower()
    if leisure in OPEN_AREA_TAGS["leisure"]:
        return leisure
    amenity = (tags.get("amenity") or "").strip().lower()
    if amenity in OPEN_AREA_TAGS["amenity"]:
        return amenity
    place = (tags.get("place") or "").strip().lower()
    if place in OPEN_AREA_TAGS["place"]:
        return place
    landuse = (tags.get("landuse") or "").strip().lower()
    if landuse in OPEN_AREA_TAGS["landuse"]:
        return landuse
    natural = (tags.get("natural") or "").strip().lower()
    if natural in OPEN_AREA_TAGS["natural"]:
        return natural
    return "open_area"


def _query_overpass(endpoints: list[str], query: str, timeout: int) -> dict | None:
    """Kirim query ke beberapa endpoint Overpass; kembalikan JSON pertama yang sah.

    Endpoint publik sering membalas 502/504 atau halaman HTML berisi error walau
    status 200. Tiap endpoint dicoba sekali (tanpa putaran ulang: percobaan
    ulang menahan thread pekerja selama pengguna menunggu). Endpoint yang gagal
    dilewati; yang pertama mengembalikan JSON sah dipakai.
    """
    import httpx

    headers = {"User-Agent": "Rutantara/1.0 (safe-routing)", "Accept": "application/json"}
    for url in endpoints:
        try:
            resp = httpx.post(url, data={"data": query}, timeout=timeout + 5, headers=headers)
            if resp.status_code != 200:
                log.warning("overpass_bad_status", url=url, status=resp.status_code)
                continue
            # Overpass kadang membalas 200 dengan halaman HTML berisi error
            # (mis. database hilang). Hanya terima JSON yang benar.
            body = resp.text.lstrip()
            if not body.startswith("{"):
                log.warning("overpass_non_json", url=url)
                continue
            data = resp.json()
            if not isinstance(data, dict):
                log.warning("overpass_non_dict", url=url)
                continue
            if not data.get("elements"):
                log.warning("overpass_empty", url=url)
                continue
            return data
        except (httpx.HTTPError, ValueError) as exc:
            log.warning("overpass_endpoint_gagal", url=url, error=type(exc).__name__)
    return None


class OpenAreaFetcher:
    """Ambil data OSM (bangunan, ruang terbuka, penalti) dengan cache di disk.

    Satu query Overpass gabungan (bukan tiga request terpisah) agar hemat kuota
    dan lebih cepat. Hasil disimpan sebagai JSON di disk sehingga tidak diunduh
    ulang dalam masa berlaku cache. Ada juga cache memori jangka pendek.
    """

    def __init__(self, settings: Any | None = None) -> None:
        self._s = settings or get_settings()
        self._memo: dict[tuple[float, float, int], tuple[float, dict[str, Any]]] = {}
        self._locks: dict[tuple[float, float, int], asyncio.Lock] = {}

    def _cache_dir(self) -> Path:
        path = Path(self._s.open_area_cache_dir)
        if not path.is_absolute():
            path = self._s.data_dir.parent.parent / self._s.open_area_cache_dir
        features = path / "features"
        features.mkdir(parents=True, exist_ok=True)
        return features

    def _cache_path(self, lat: float, lon: float, radius: int) -> Path:
        # Versi cache ikut dalam nama file agar perubahan bentuk data (mis.
        # tambahan data jalan) tidak memakai berkas cache lama yang tidak lengkap.
        key = f"v{_CACHE_VERSION}_{round(lat, 4):.4f}_{round(lon, 4):.4f}_{radius}"
        return self._cache_dir() / f"features_{key}.json"

    def _endpoints(self) -> list[str]:
        raw = getattr(self._s, "open_area_overpass_endpoints", "") or ""
        urls = [u.strip() for u in raw.split(",") if u.strip()]
        if self._s.overpass_url and self._s.overpass_url not in urls:
            urls.append(self._s.overpass_url)
        return urls

    @staticmethod
    def _build_query(lat: float, lon: float, radius: int, timeout: int) -> str:
        """Query Overpass gabungan: bangunan tinggi + ruang terbuka + penalti.

        Memakai `nwr` (node/way/relation), bukan hanya `way`: taman besar dan
        kompleks gedung sering dipetakan sebagai relation multipolygon.

        Bangunan difilter di sisi server: hanya yang punya tag height /
        building:levels, atau bertipe bangunan yang umumnya bertingkat. Bangunan
        tanpa data tinggi tidak mungkin lolos ambang (default 2 lantai = 6 m <
        12 m), jadi membuangnya hanya mengurangi beban tanpa mengubah hasil.
        """
        around = f"around:{radius},{lat},{lon}"
        leisure = "|".join(OPEN_AREA_TAGS["leisure"])
        landuse = "|".join(OPEN_AREA_TAGS["landuse"])
        amenity = "|".join(OPEN_AREA_TAGS["amenity"])
        place = "|".join(OPEN_AREA_TAGS["place"])
        natural = "|".join(OPEN_AREA_TAGS["natural"])
        tipe_tinggi = "|".join(sorted(_TIPE_BANGUNAN_TINGGI))
        jalan = "|".join(sorted(_JALAN_UNTUK_JALAN_KAKI))
        return (
            f"[out:json][timeout:{timeout}];"
            "("
            f'nwr["building"]["height"]({around});'
            f'nwr["building"]["building:levels"]({around});'
            f'nwr["building"~"^({tipe_tinggi})$"]({around});'
            f'nwr["leisure"~"^({leisure})$"]({around});'
            f'nwr["landuse"~"^({landuse})$"]({around});'
            f'nwr["amenity"~"^({amenity})$"]({around});'
            f'nwr["place"~"^({place})$"]({around});'
            f'nwr["natural"~"^({natural})$"]({around});'
            f'nwr["bridge"]({around});'
            f'nwr["power"~"^(line|minor_line)$"]({around});'
            f'nwr["highway"~"^({jalan})$"]({around});'
            ");"
            "out tags geom;"
        )

    @staticmethod
    def _rings_from_element(el: dict) -> list[list[tuple[float, float]]]:
        """Ambil ring luar dari way (`geometry`) atau relation (`members`).

        Relation multipolygon di Overpass `out geom` mengembalikan `members`,
        masing-masing dengan `geometry` sendiri. Tiap anggota luar dijadikan
        satu ring; ini cukup untuk menilai luas dan jarak tepi.
        """
        rings: list[list[tuple[float, float]]] = []

        geometry = el.get("geometry")
        if isinstance(geometry, list) and len(geometry) >= 2:
            ring = [(float(p["lon"]), float(p["lat"])) for p in geometry
                    if isinstance(p, dict) and "lon" in p and "lat" in p]
            if len(ring) >= 2:
                rings.append(ring)
            return rings

        members = el.get("members")
        if isinstance(members, list):
            for m in members:
                if not isinstance(m, dict) or m.get("role") not in (None, "", "outer"):
                    continue
                g = m.get("geometry")
                if not isinstance(g, list) or len(g) < 2:
                    continue
                ring = [(float(p["lon"]), float(p["lat"])) for p in g
                        if isinstance(p, dict) and "lon" in p and "lat" in p]
                if len(ring) >= 2:
                    rings.append(ring)
        return rings

    def _fetch_sync(self, lat: float, lon: float, radius: int) -> dict[str, Any] | None:
        """Unduh dari Overpass (fallback multi-endpoint), lalu parse jadi model."""
        timeout = int(getattr(self._s, "open_area_overpass_timeout", 45))
        query = self._build_query(lat, lon, radius, timeout)
        payload = _query_overpass(self._endpoints(), query, timeout)
        if payload is None:
            return None

        elements = payload.get("elements") or []
        if not isinstance(elements, list):
            return None
        return self._parse_elements(elements)

    def _parse_elements(self, elements: list[dict]) -> dict[str, Any]:
        """Ubah elemen Overpass (out geom) menjadi bangunan/area/penalti/jalan."""
        bangunan: list[HighBuilding] = []
        areas: list[tuple[str, str | None, list[tuple[float, float]]]] = []
        penalti: list[PenaltyFeature] = []
        jalan: list[list[tuple[float, float]]] = []

        for el in elements:
            if not isinstance(el, dict):
                continue
            tags = el.get("tags") or {}
            rings = self._rings_from_element(el)
            if not rings:
                continue

            # Jalan (dipakai untuk graph jalan kaki lokal)
            if tags.get("highway") and tags["highway"] in _JALAN_UNTUK_JALAN_KAKI:
                ring = max(rings, key=len)
                if len(ring) >= 2:
                    jalan.append(ring)
                continue

            # Bangunan
            if tags.get("building"):
                if not is_high_building(tags, self._s):
                    continue
                tinggi = effective_height(tags, self._s)
                ring = max(rings, key=len)
                clat, clon = centroid(ring) if len(ring) >= 3 else (ring[0][1], ring[0][0])
                bangunan.append(
                    HighBuilding(lat=clat, lon=clon, tinggi_m=tinggi,
                                 radius_m=_radius_bangunan(tinggi))
                )
                continue

            # Jembatan / jalur listrik (penalti)
            if tags.get("bridge") or tags.get("power") in {"line", "minor_line"}:
                kind = "jembatan" if tags.get("bridge") else "listrik"
                ring = max(rings, key=len)
                if len(ring) >= 3:
                    clat, clon = centroid(ring)
                else:
                    clat = sum(p[1] for p in ring) / len(ring)
                    clon = sum(p[0] for p in ring) / len(ring)
                penalti.append(PenaltyFeature(kind=kind, lat=clat, lon=clon))
                continue

            # Ruang terbuka: satu entri per ring (multipolygon bisa punya beberapa)
            jenis = classify_area_kind(tags)
            if jenis == "open_area":
                continue
            for ring in rings:
                if len(ring) < 3:
                    continue
                areas.append((jenis, tags.get("name") or tags.get("name:id"), ring))

        return {"buildings": bangunan, "areas": areas, "penalties": penalti, "roads": jalan}

    async def fetch(self, lat: float, lon: float) -> dict[str, Any] | None:
        """Ambil bangunan/ruang terbuka/penalti di sekitar (lat, lon).

        Urutan: cache memori -> cache disk -> Overpass. Hasil sukses disimpan
        ke kedua cache agar request berikutnya tidak mengunduh ulang.
        """
        if not (self._s.open_area_osm_enabled and self._s.overpass_enabled):
            return None
        lat, lon = osm_tile(lat, lon)
        radius = int(self._s.open_area_radius_m) + _TILE_PAD_M
        key = (lat, lon, radius)
        now = time.monotonic()
        cached = self._memo.get(key)
        if cached and now - cached[0] < self._s.open_area_cache_ttl_seconds:
            return cached[1]

        lock = self._locks.setdefault(key, asyncio.Lock())
        async with lock:
            cached = self._memo.get(key)
            if cached and time.monotonic() - cached[0] < self._s.open_area_cache_ttl_seconds:
                return cached[1]

            # Cache disk: hindari unduhan ulang antar restart proses.
            path = self._cache_path(lat, lon, radius)
            from_disk = await asyncio.to_thread(self._load_disk, path)
            if from_disk is not None:
                self._memo[key] = (time.monotonic(), from_disk)
                return from_disk

            data = await asyncio.to_thread(self._fetch_sync, lat, lon, radius)
            if data is None:
                # Overpass down (often right after a big quake): old map data beats none.
                return await asyncio.to_thread(self._load_disk, path, False)
            # Jangan simpan hasil kosong: bisa jadi dari mirror yang tidak
            # sinkron dan akan menghalangi percobaan endpoint lain.
            if data is not None and (data.get("buildings") or data.get("areas")):
                self._memo[key] = (time.monotonic(), data)
                await asyncio.to_thread(self._save_disk, path, data)
                while len(self._memo) > _MAX_CACHE_ENTRIES:
                    self._memo.pop(next(iter(self._memo)))
            return data

    def _load_disk(self, path: Path, fresh_only: bool = True) -> dict[str, Any] | None:
        if not path.is_file():
            return None
        try:
            if fresh_only and time.time() - path.stat().st_mtime > self._s.open_area_cache_ttl_seconds:
                return None
            raw = json.loads(path.read_text(encoding="utf-8"))
            return {
                "buildings": [HighBuilding(**b) for b in raw.get("buildings", [])],
                "areas": [(a[0], a[1], [tuple(p) for p in a[2]]) for a in raw.get("areas", [])],
                "penalties": [PenaltyFeature(**p) for p in raw.get("penalties", [])],
                "roads": [[tuple(p) for p in r] for r in raw.get("roads", [])],
            }
        except (OSError, ValueError, TypeError, KeyError):
            return None

    def _save_disk(self, path: Path, data: dict[str, Any]) -> None:
        try:
            payload = {
                "buildings": [
                    {"lat": b.lat, "lon": b.lon, "tinggi_m": b.tinggi_m, "radius_m": b.radius_m}
                    for b in data.get("buildings", [])
                ],
                "areas": [[a[0], a[1], [[float(x), float(y)] for x, y in a[2]]]
                          for a in data.get("areas", [])],
                "penalties": [{"kind": p.kind, "lat": p.lat, "lon": p.lon}
                              for p in data.get("penalties", [])],
                "roads": [[[float(x), float(y)] for x, y in r] for r in data.get("roads", [])],
            }
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(payload), encoding="utf-8")
            os.replace(tmp, path)
        except (OSError, TypeError, ValueError):
            log.warning("osm_cache_save_gagal", path=str(path))


_fetcher: OpenAreaFetcher | None = None


def get_open_area_fetcher() -> OpenAreaFetcher:
    """Fetcher proses-tunggal agar cache OSM dipakai bersama antar request."""
    global _fetcher
    if _fetcher is None:
        _fetcher = OpenAreaFetcher()
    return _fetcher


def reset_open_area_cache() -> None:
    """Kosongkan cache memori (dipakai test dan refresh manual)."""
    global _fetcher
    if _fetcher is not None:
        _fetcher._memo.clear()
