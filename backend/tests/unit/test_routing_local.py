"""Regression tests with synthetic roads; no network or real evacuation claims."""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from shapely.geometry import Polygon, box

from app.domain.routing import validation
from app.domain.routing.discovery import parse_discovery
from app.domain.routing.engine import OSRMClient, RoutingEngine
from app.domain.routing.locality import LocalScope, distance_m
from app.domain.routing.safe_zone import SafePoint, rank_candidates
from app.domain.routing.validation import tsunami_path_allowed, validate_route
from app.services.routing import RoutingService

ORIGIN = (106.8, -6.2)
NEAR = (106.805, -6.2)
FAR = (107.0, -6.2)
SCOPE = LocalScope(ORIGIN, 2000)


def point(i, coord, kind="titik_kumpul"):
    return SafePoint(i, f"Titik {i}", kind, coord[1], coord[0], 20, 500)


def road(coords, duration=300):
    return {"distance": sum(distance_m(a, b) for a, b in zip(coords, coords[1:])),
            "duration": duration, "geometry": {"type": "LineString", "coordinates": [list(c) for c in coords]},
            "legs": [{"steps": [{"name": "Jalan Uji", "distance": 100, "maneuver": {"type": "turn", "modifier": "left"}}]}]}


@pytest.mark.asyncio
async def test_table_columns_correct(monkeypatch):
    client = OSRMClient()
    get = AsyncMock(return_value={"durations": [[11, 22, None]], "distances": [[100, 200, None]]})
    monkeypatch.setattr(client, "_get", get)
    assert await client.table("foot", ORIGIN, [NEAR, FAR, (106.81, -6.2)]) == [(11, 100), (22, 200), None]
    path, mode = get.call_args.args
    assert "destinations=1;2;3" in path and "radiuses=75.0;75.0;75.0;75.0" in path
    assert mode == "foot"


def test_valid_geometry():
    assert validate_route(road([ORIGIN, NEAR]), SCOPE, NEAR) is not None


@pytest.mark.parametrize("coords,destination", [
    ([ORIGIN, FAR], FAR),
    ([(106.79, -6.2), NEAR], NEAR),
    ([ORIGIN, (106.805, -6.21)], NEAR),
    ([ORIGIN, (106.8, -6.23), NEAR], NEAR),
    ([ORIGIN, (106.8, -6.213), NEAR], NEAR),
])
def test_reject_remote_snap_destination_and_detour(coords, destination):
    assert validate_route(road(coords), SCOPE, destination) is None


def test_bad_distance_or_missing_geometry():
    invalid = road([ORIGIN, NEAR]); invalid["distance"] = 0
    assert validate_route(invalid, SCOPE, NEAR) is None
    assert validate_route({"distance": 100, "duration": 10}, SCOPE, NEAR) is None


def test_boundary_checks_full_segment_not_only_vertices():
    outer = box(106.79, -6.21, 106.82, -6.19)
    hole = box(106.802, -6.202, 106.803, -6.198)
    scope = LocalScope(ORIGIN, 2000, Polygon(outer.exterior.coords, [hole.exterior.coords]), "Wilayah Uji")
    assert scope.contains(ORIGIN) and scope.contains(NEAR)
    assert validate_route(road([ORIGIN, NEAR]), scope, NEAR) is None
    around = [ORIGIN, (106.801, -6.203), (106.804, -6.203), NEAR]
    assert validate_route(road(around), scope, NEAR) is not None


def test_tsunami_exit_and_no_reentry(monkeypatch):
    zone = SimpleNamespace(geom=box(106.799, -6.205, 106.802, -6.195))
    monkeypatch.setattr(validation, "zona_tsunami_polygon", lambda: zone)
    assert tsunami_path_allowed([ORIGIN, NEAR])
    assert not tsunami_path_allowed([ORIGIN, NEAR, ORIGIN, NEAR])
    assert not tsunami_path_allowed([(106.797, -6.2), NEAR])
    assert not tsunami_path_allowed([ORIGIN, (106.801, -6.2)])
    monkeypatch.setattr(validation, "zona_tsunami_polygon", lambda: None)
    assert not tsunami_path_allowed([ORIGIN, NEAR])


@pytest.mark.asyncio
async def test_engine_tries_next_after_invalid_road():
    near2 = (106.808, -6.2)
    osrm = SimpleNamespace(table=AsyncMock(return_value=[(100, 550), (200, 880)]), route=AsyncMock(side_effect=[{"routes": []}, {"routes": [road([ORIGIN, near2])]}]))
    engine = RoutingEngine(osrm=osrm)
    options = await engine.compute_routes(ORIGIN[1], ORIGIN[0], [point(1, NEAR), point(2, near2)], scope=SCOPE)
    assert len(options) == 1 and options[0].tujuan.id == 2 and options[0].sumber == "osrm"
    assert any("kiri" in step for step in options[0].petunjuk)


@pytest.mark.asyncio
async def test_table_failure_still_searches_real_road():
    osrm = SimpleNamespace(table=AsyncMock(return_value=None), route=AsyncMock(return_value={"routes": [road([ORIGIN, NEAR])]}))
    options = await RoutingEngine(osrm=osrm).compute_routes(ORIGIN[1], ORIGIN[0], [point(1, NEAR)], scope=SCOPE)
    assert len(options) == 1 and options[0].geometri is not None


@pytest.mark.asyncio
async def test_osrm_failure_never_returns_line_or_remote_destination():
    osrm = SimpleNamespace(table=AsyncMock(return_value=None), route=AsyncMock(return_value=None))
    engine = RoutingEngine(osrm=osrm)
    assert await engine.compute_routes(ORIGIN[1], ORIGIN[0], [point(1, NEAR), point(2, FAR)], scope=SCOPE) == []
    assert osrm.route.await_count == 1
    assert osrm.table.call_args.args[2] == [NEAR]


@pytest.mark.asyncio
async def test_null_table_cell_is_not_treated_as_zero():
    osrm = SimpleNamespace(table=AsyncMock(return_value=[None]), route=AsyncMock())
    assert await RoutingEngine(osrm=osrm).compute_routes(ORIGIN[1], ORIGIN[0], [point(1, NEAR)], scope=SCOPE) == []
    osrm.route.assert_not_called()


def test_mode_graphs_are_not_silently_reused(monkeypatch):
    client = OSRMClient()
    monkeypatch.setattr(client, "_s", SimpleNamespace(osrm_default_profile="foot", osrm_url="http://foot", osrm_foot_url="", osrm_bike_url="", osrm_car_url="http://car"))
    assert client.url_for("foot") == "http://foot"
    assert client.url_for("car") == "http://car"
    assert client.url_for("bike") is None


def test_nearest_reports_real_distance():
    p = point(1, NEAR)
    assert rank_candidates(ORIGIN[1], ORIGIN[0], [p])[0][1] == pytest.approx(distance_m(ORIGIN, NEAR)/1000)


def test_discovery_never_promotes_generic_or_distant_points():
    payload = {"elements": [
        {"id": 1, "type": "node", "lat": NEAR[1], "lon": NEAR[0], "tags": {"emergency": "assembly_point"}},
        {"id": 2, "type": "node", "lat": NEAR[1], "lon": NEAR[0], "tags": {"leisure": "park"}},
        {"id": 3, "type": "node", "lat": FAR[1], "lon": FAR[0], "tags": {"emergency": "assembly_point"}},
    ]}
    found = parse_discovery(payload, ORIGIN[1], ORIGIN[0], 2000)
    assert len(found) == 1 and found[0]["terverifikasi"] is False


@pytest.mark.asyncio
async def test_service_never_falls_back_to_wrong_type_demo_or_distant():
    svc = RoutingService(None)
    def row(i, coord, kind, source):
        p = point(i, coord, kind)
        return SimpleNamespace(**p.__dict__, sumber=source, meta=None)
    svc.titik_repo = SimpleNamespace(nearby_active=AsyncMock(return_value=[
        row(1, FAR, "titik_kumpul", "manual"), row(2, NEAR, "rumah_sakit", "manual"),
        row(3, NEAR, "titik_kumpul", "demo"), row(4, NEAR, "titik_kumpul", "osm")]))
    result = await svc.search(ORIGIN[1], ORIGIN[0], jenis="titik_kumpul")
    assert result.status == "tidak_ada_titik" and not result.routes
