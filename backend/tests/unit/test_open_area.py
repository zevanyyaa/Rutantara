"""Test logika penilaian ruang terbuka OSM (tanpa jaringan).

Semua geometri sintetis: tidak ada panggilan Overpass/jaringan di sini.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.domain.routing import open_area as oa


@pytest.fixture
def settings():
    return SimpleNamespace(
        open_area_radius_m=800,
        open_area_high_building_m=12.0,
        open_area_high_building_levels=4.0,
        open_area_meter_per_level=3.0,
        open_area_default_levels=2.0,
        open_area_safety_factor=1.5,
        open_area_top_n=3,
        open_area_min_m2=50.0,
        open_area_penalty_bridge=0.25,
        open_area_penalty_powerline=0.20,
    )


def square(lat: float, lon: float, side_m: float = 100.0):
    """Ring kotak (lon, lat) dengan sisi side_m meter di sekitar (lat, lon)."""
    dlat = side_m / 2 / 110_540.0
    dlon = side_m / 2 / (111_320.0 * 0.999)
    return [
        (lon - dlon, lat - dlat),
        (lon + dlon, lat - dlat),
        (lon + dlon, lat + dlat),
        (lon - dlon, lat + dlat),
        (lon - dlon, lat - dlat),
    ]


# ---------------------------------------------------------------- tag parsing


def test_parse_number_variants():
    assert oa._parse_number("12") == 12.0
    assert oa._parse_number("12.5 m") == 12.5
    assert oa._parse_number("12,5") == 12.5
    assert oa._parse_number("") is None
    assert oa._parse_number(None) is None
    assert oa._parse_number("abc") is None
    assert oa._parse_number(0) is None  # 0 bukan tinggi valid
    assert oa._parse_number(-3) is None


def test_high_building_by_height(settings):
    assert oa.is_high_building({"height": "12"}, settings) is True
    assert oa.is_high_building({"height": "11.9"}, settings) is False


def test_high_building_by_levels(settings):
    assert oa.is_high_building({"building:levels": "4"}, settings) is True
    assert oa.is_high_building({"building:levels": "3"}, settings) is False


def test_high_building_unknown_tags_not_high(settings):
    # Bangunan tanpa height/levels tidak otomatis dianggap tinggi.
    assert oa.is_high_building({"building": "yes"}, settings) is False


def test_effective_height_uses_levels_times_3m(settings):
    assert oa.effective_height({"building:levels": "5"}, settings) == 15.0


def test_effective_height_default_two_levels(settings):
    # Default 2 lantai x 3 m = 6 m.
    assert oa.effective_height({}, settings) == 6.0


def test_effective_height_prefers_height_tag(settings):
    assert oa.effective_height({"height": "30", "building:levels": "2"}, settings) == 30.0


# ---------------------------------------------------------------- geometri


def test_polygon_area_100m_square(settings):
    ring = square(-6.2, 106.8, 100.0)
    luas = oa._polygon_area_m2(ring)
    # Toleransi longgar: proyeksi lokal sederhana.
    assert 9_500 < luas < 10_500


def test_centroid_of_square_is_center():
    ring = square(-6.2, 106.8, 100.0)
    lat, lon = oa.centroid(ring)
    assert lat == pytest.approx(-6.2, abs=1e-4)
    assert lon == pytest.approx(106.8, abs=1e-4)


def test_distance_to_polygon_inside_is_zero():
    ring = square(-6.2, 106.8, 100.0)
    assert oa.jarak_ke_poligon_m(-6.2, 106.8, ring) == 0.0


def test_distance_to_polygon_outside_is_positive():
    ring = square(-6.2, 106.8, 100.0)
    d = oa.jarak_ke_poligon_m(-6.2, 106.8015, ring)  # ~166 m ke timur
    assert d > 50


# ------------------------------------------------- aturan 1,5 x tinggi bangunan


def test_area_safe_when_far_enough(settings):
    """Bangunan 20 m -> butuh 30 m jarak. Area 50 m dari tepi = aman."""
    ring = square(-6.2, 106.8, 100.0)
    # Bangunan di timur, 50 m dari tepi timur area.
    b_lat, b_lon = -6.2, 106.8 + (50 + 50) / (111_320.0 * 0.999)
    buildings = [oa.HighBuilding(lat=b_lat, lon=b_lon, tinggi_m=20.0, radius_m=0.0)]
    hasil = oa.analyse_areas(
        user_lat=-6.2, user_lon=106.8, areas=[("park", "Taman Uji", ring)],
        buildings=buildings, penalties=[], settings=settings,
    )
    assert len(hasil) == 1
    a = hasil[0]
    assert a.tinggi_bangunan_m == 20.0
    assert a.jarak_aman_m == 30.0  # 1.5 x 20
    assert a.aman is True


def test_area_unsafe_when_too_close(settings):
    """Bangunan 40 m -> butuh 60 m. Area hanya 10 m dari tepi = tidak aman."""
    ring = square(-6.2, 106.8, 100.0)
    b_lat, b_lon = -6.2, 106.8 + (10 + 50) / (111_320.0 * 0.999)
    buildings = [oa.HighBuilding(lat=b_lat, lon=b_lon, tinggi_m=40.0, radius_m=0.0)]
    hasil = oa.analyse_areas(
        user_lat=-6.2, user_lon=106.8, areas=[("park", "Taman Uji", ring)],
        buildings=buildings, penalties=[], settings=settings,
    )
    a = hasil[0]
    assert a.jarak_aman_m == 60.0
    assert a.aman is False


def test_building_radius_reduces_effective_distance(settings):
    """Radius puing bangunan mengurangi jarak bebas efektif."""
    ring = square(-6.2, 106.8, 100.0)
    b_lat, b_lon = -6.2, 106.8 + (40 + 50) / (111_320.0 * 0.999)
    tanpa_radius = oa.analyse_areas(
        user_lat=-6.2, user_lon=106.8, areas=[("park", None, ring)],
        buildings=[oa.HighBuilding(b_lat, b_lon, 20.0, 0.0)], penalties=[], settings=settings,
    )[0]
    dengan_radius = oa.analyse_areas(
        user_lat=-6.2, user_lon=106.8, areas=[("park", None, ring)],
        buildings=[oa.HighBuilding(b_lat, b_lon, 20.0, 15.0)], penalties=[], settings=settings,
    )[0]
    assert dengan_radius.jarak_bangunan_m < tanpa_radius.jarak_bangunan_m


# ---------------------------------------------------------------- penalti


def test_bridge_penalty_applied(settings):
    ring = square(-6.2, 106.8, 100.0)
    penalties = [oa.PenaltyFeature(kind="jembatan", lat=-6.2, lon=106.8)]
    a = oa.analyse_areas(
        user_lat=-6.2, user_lon=106.8, areas=[("park", None, ring)],
        buildings=[], penalties=penalties, settings=settings,
    )[0]
    assert a.penalti > 0
    assert any("jembatan" in x.lower() for x in a.alasan_penalti)


def test_powerline_penalty_applied(settings):
    ring = square(-6.2, 106.8, 100.0)
    penalties = [oa.PenaltyFeature(kind="listrik", lat=-6.2, lon=106.8)]
    a = oa.analyse_areas(
        user_lat=-6.2, user_lon=106.8, areas=[("park", None, ring)],
        buildings=[], penalties=penalties, settings=settings,
    )[0]
    assert a.penalti > 0
    assert any("listrik" in x.lower() for x in a.alasan_penalti)


def test_penalty_capped(settings):
    ring = square(-6.2, 106.8, 100.0)
    penalties = [oa.PenaltyFeature("jembatan", -6.2, 106.8) for _ in range(20)]
    a = oa.analyse_areas(
        user_lat=-6.2, user_lon=106.8, areas=[("park", None, ring)],
        buildings=[], penalties=penalties, settings=settings,
    )[0]
    assert a.penalti <= 0.6


# ---------------------------------------------------------------- filter & skor


def test_area_below_min_size_is_dropped(settings):
    kecil = square(-6.2, 106.8, 5.0)  # 25 m2 < 50 m2
    hasil = oa.analyse_areas(
        user_lat=-6.2, user_lon=106.8, areas=[("park", None, kecil)],
        buildings=[], penalties=[], settings=settings,
    )
    assert hasil == []


def test_area_beyond_radius_is_dropped(settings):
    jauh = square(-6.3, 106.8, 100.0)  # ~11 km
    hasil = oa.analyse_areas(
        user_lat=-6.2, user_lon=106.8, areas=[("park", None, jauh)],
        buildings=[], penalties=[], settings=settings,
    )
    assert hasil == []


def test_top_n_limited(settings):
    areas = [("park", f"Taman {i}", square(-6.2, 106.8 + i * 0.001, 100.0)) for i in range(6)]
    hasil = oa.analyse_areas(
        user_lat=-6.2, user_lon=106.8, areas=areas, buildings=[], penalties=[],
        settings=settings, top_n=3,
    )
    assert len(hasil) == 3


def test_safe_areas_ranked_before_unsafe(settings):
    """Area aman harus muncul lebih dulu walau lebih jauh dari pengguna."""
    # Bangunan tinggi tepat di tengah area pertama -> area itu tidak aman.
    tidak_aman = square(-6.2, 106.8, 100.0)
    # Area kedua berjarak ~300 m ke timur -> jauh dari bangunan -> aman.
    aman = square(-6.2, 106.8 + 300 / (111_320.0 * 0.999), 100.0)
    hasil = oa.analyse_areas(
        user_lat=-6.2, user_lon=106.8,
        areas=[("park", "Dekat gedung", tidak_aman), ("park", "Jauh gedung", aman)],
        buildings=[oa.HighBuilding(-6.2, 106.8, 30.0, 0.0)],
        penalties=[], settings=settings, top_n=3,
    )
    assert len(hasil) == 2
    assert hasil[0].nama == "Jauh gedung"
    assert hasil[0].aman is True
    assert hasil[1].aman is False


def test_score_in_valid_range(settings):
    ring = square(-6.2, 106.8, 100.0)
    a = oa.analyse_areas(
        user_lat=-6.2, user_lon=106.8, areas=[("park", None, ring)],
        buildings=[], penalties=[], settings=settings,
    )[0]
    assert 0.0 <= a.skor <= 1.0


def test_score_penalised_area_is_lower(settings):
    ring = square(-6.2, 106.8, 100.0)
    tanpa = oa.analyse_areas(
        user_lat=-6.2, user_lon=106.8, areas=[("park", None, ring)],
        buildings=[], penalties=[], settings=settings,
    )[0]
    dengan = oa.analyse_areas(
        user_lat=-6.2, user_lon=106.8, areas=[("park", None, ring)],
        buildings=[], penalties=[oa.PenaltyFeature("jembatan", -6.2, 106.8)], settings=settings,
    )[0]
    assert dengan.skor < tanpa.skor


# ---------------------------------------------------------------- klasifikasi


def test_classify_area_kind_priority():
    assert oa.classify_area_kind({"leisure": "park", "landuse": "grass"}) == "park"
    assert oa.classify_area_kind({"amenity": "parking"}) == "parking"
    assert oa.classify_area_kind({"place": "square"}) == "square"
    assert oa.classify_area_kind({"landuse": "grass"}) == "grass"
    assert oa.classify_area_kind({"building": "yes"}) == "open_area"


def test_label_falls_back_to_kind():
    a = oa.OpenArea(id="x", lat=0, lon=0, jenis="park")
    assert a.label() == "Taman"
    b = oa.OpenArea(id="x", lat=0, lon=0, jenis="park", nama="Taman Suropati")
    assert b.label() == "Taman Suropati"


async def test_service_lists_safe_area_first_even_with_lower_score(monkeypatch):
    """A big, close area next to a tall building must not be recommended first."""
    from app.services import routing as rs

    unsafe = oa.OpenArea(id="u", lat=0, lon=0, jenis="park", aman=False, skor=0.9)
    safe = oa.OpenArea(id="s", lat=0, lon=0, jenis="park", aman=True, skor=0.5)

    class Fetcher:
        async def fetch(self, lat, lon):
            return {"areas": [], "buildings": [], "penalties": [], "roads": []}

    class Router:
        async def route(self, *args):
            return None

    monkeypatch.setattr(rs, "get_open_area_fetcher", Fetcher)
    monkeypatch.setattr(rs, "get_walk_router", Router)
    monkeypatch.setattr(rs, "analyse_areas", lambda **kw: [unsafe, safe])
    svc = rs.RoutingService(None)
    svc._s = SimpleNamespace(open_area_radius_m=800, open_area_osm_enabled=True,
                             overpass_enabled=True, open_area_top_n=3)

    hasil = await svc.search_open_area(0.0, 0.0)

    assert [x.area.id for x in hasil.lokasi] == ["s", "u"]


def test_fetcher_shares_tile_and_serves_stale_cache_when_overpass_down(settings, tmp_path):
    import asyncio
    import os

    settings.open_area_osm_enabled = settings.overpass_enabled = True
    settings.open_area_cache_ttl_seconds = 60
    settings.open_area_cache_dir = str(tmp_path)
    calls = []
    data = {"buildings": [], "areas": [("taman", "Taman", square(-0.95, 100.35))],
            "penalties": [], "roads": []}
    fetcher = oa.OpenAreaFetcher(settings)
    fetcher._fetch_sync = lambda lat, lon, radius: calls.append((lat, lon, radius)) or data
    asyncio.run(fetcher.fetch(-0.9501, 100.3502))
    assert calls == [(-0.95, 100.35, 1200)]

    # Expire the file, drop the memory cache, and take Overpass down.
    path = next(tmp_path.rglob("features_*.json"))
    os.utime(path, (0, 0))
    fetcher._memo.clear()
    fetcher._fetch_sync = lambda lat, lon, radius: None
    stale = asyncio.run(fetcher.fetch(-0.9499, 100.3498))
    assert stale is not None and stale["areas"][0][1] == "Taman"
