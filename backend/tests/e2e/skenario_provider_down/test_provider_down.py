"""E2E: satu sumber data down TIDAK membuat sistem crash."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.e2e


async def test_geo_filter_and_dedup_resilient():
    """Pipeline tetap berkomitmen walau sebagian event invalid."""
    from datetime import UTC, datetime

    from app.ingestion.dedup import dedup_events
    from app.ingestion.geo_filter import filter_events
    from app.ingestion.normalize import RawEvent, normalize_event

    raws = [
        RawEvent(sumber="USGS", waktu_utc=datetime(2024, 1, 1, tzinfo=UTC),
                 lat=-0.9, lon=119.8, magnitudo=6.1, lokasi="Palu, Indonesia"),
        RawEvent(sumber="EMSC", waktu_utc=datetime(2024, 1, 1, 0, 0, 5, tzinfo=UTC),
                 lat=-0.9, lon=119.8, magnitudo=6.0, lokasi="Sulawesi, Indonesia"),
        # di luar Indonesia
        RawEvent(sumber="USGS", waktu_utc=datetime(2024, 1, 1, tzinfo=UTC),
                 lat=3.1, lon=101.7, magnitudo=5.0, lokasi="Kuala Lumpur, Malaysia"),
    ]
    kept = filter_events(raws)
    assert len(kept) == 2
    norm = [normalize_event(r, wilayah="Sulawesi") for r in kept]
    dd = dedup_events(norm)
    assert len(dd.kanonik) == 1


async def test_osrm_down_fallback():
    """Routing fallback menghasilkan rute garis lurus bila OSRM tak tersedia."""
    from app.domain.routing.engine import RoutingEngine
    from app.domain.routing.safe_zone import SafePoint

    engine = RoutingEngine()
    candidates = [SafePoint(id=1, nama="Shelter", jenis="shelter", lat=-0.5,
                            lon=120.0, elevasi_m=30, kapasitas=500)]
    # Paksa tabel None (simulasi OSRM down)
    async def fake_table(*a, **k):
        return None
    engine.osrm.table = fake_table  # type: ignore[assignment]

    routes = await engine.compute_routes(-0.9, 119.85, candidates, mode="foot")
    assert routes
    assert routes[0].sumber == "fallback"
    assert routes[0].geometri["type"] == "LineString"


async def test_sumber_status_shows_unknown_when_no_data(client):
    r = await client.get("/api/v1/sumber/status")
    assert r.status_code == 200
    data = r.json()
    assert len(data) == 4
    assert all("status" in s for s in data)
