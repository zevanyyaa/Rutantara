"""Test routing fallback & scoring."""

from __future__ import annotations

from types import SimpleNamespace

from app.domain.routing.buildings import (
    LargeBuilding,
    _buildings_from_payload,
    _polygon_area_m2,
    route_building_exposure,
)
from app.domain.routing.fallback import garis_lurus_route
from app.domain.routing.scoring import RouteCandidate, score_route


def test_fallback_line():
    r = garis_lurus_route(-6.2, 106.8, -6.5, 107.1, "foot")
    assert r["sumber"] == "fallback"
    assert r["geometri"]["type"] == "LineString"
    assert r["jarak_m"] > 0
    assert r["durasi_detik"] > 0


def test_scoring_prefers_closer_and_safer():
    dekat_aman = RouteCandidate(1, durasi_detik=1200, jarak_m=1000, risiko=0.0, kapasitas=1000)
    jauh_berbahaya = RouteCandidate(2, durasi_detik=3600, jarak_m=5000, risiko=0.8, kapasitas=1000)
    assert score_route(dekat_aman) > score_route(jauh_berbahaya)


def test_tsunami_mode_prefers_high_elevation():
    rendah = RouteCandidate(1, durasi_detik=1200, jarak_m=1000, risiko=0.5,
                            kapasitas=500, elevasi_m=2)
    tinggi = RouteCandidate(2, durasi_detik=1200, jarak_m=1000, risiko=0.5,
                            kapasitas=500, elevasi_m=40)
    assert score_route(tinggi, tsunami_mode=True) > score_route(rendah, tsunami_mode=True)


def test_polygon_area_square():
    area = _polygon_area_m2(
        [(0.0, 0.0), (0.001, 0.0), (0.001, 0.001), (0.0, 0.001), (0.0, 0.0)]
    )
    assert 12_000 < area < 12_700


def test_building_exposure_detects_large_building_near_route():
    building = LargeBuilding(lat=0.0, lon=0.0, radius_m=10.0, area_m2=500.0)
    geometry = {"type": "LineString", "coordinates": [[-0.001, 0.0], [0.001, 0.0]]}
    exposure = route_building_exposure(geometry, [building], buffer_m=25.0)
    assert exposure.count == 1
    assert exposure.score > 0
    assert exposure.nearest_m is not None and exposure.nearest_m < 1.0


def test_building_exposure_ignores_far_buildings():
    building = LargeBuilding(lat=1.0, lon=1.0, radius_m=10.0, area_m2=500.0)
    geometry = {"type": "LineString", "coordinates": [[-0.001, 0.0], [0.001, 0.0]]}
    exposure = route_building_exposure(geometry, [building], buffer_m=25.0)
    assert exposure.count == 0
    assert exposure.score == 0


def test_buildings_from_payload_uses_center_and_levels():
    payload = {
        "elements": [
            {
                "type": "way",
                "center": {"lat": -6.2, "lon": 106.8},
                "tags": {"building": "mall", "name": "Mall Uji", "building:levels": "8"},
            },
            {
                "type": "way",
                "center": {"lat": -6.21, "lon": 106.81},
                "tags": {"building": "yes"},
            },
        ]
    }
    settings = SimpleNamespace(building_large_levels=3.0, building_large_height_m=12.0)
    buildings = _buildings_from_payload(payload, settings)
    assert len(buildings) == 1
    assert buildings[0].nama == "Mall Uji"
    assert buildings[0].levels == 8
    assert buildings[0].radius_m == 20.0
