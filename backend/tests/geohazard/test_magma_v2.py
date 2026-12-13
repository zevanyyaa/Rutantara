import asyncio
import json
import logging
import os
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from pydantic import SecretStr

from app.domain.geohazard import normalize as n
from app.domain.geohazard.service import LOGIN_PATH, FeedError, GeoService

EXAMPLE = Path(__file__).resolve().parents[2] / "config" / "magma.example.json"


@pytest.fixture
def settings(tmp_path):
    config = json.loads(EXAMPLE.read_text())
    for spec in config["endpoints"].values():
        spec["public_display"] = True
    config["lookup"]["public_display"] = True
    path = tmp_path / "magma.json"
    path.write_text(json.dumps(config))
    return SimpleNamespace(
        data_dir=tmp_path, magma_config_path=str(path), magma_app_id="test-app",
        magma_secret_key=SecretStr("test-secret"), magma_bearer_token=SecretStr(""),
        geohazard_cache_enabled=False,
    )


async def test_login_query_is_private_and_token_is_reused(settings, caplog):
    calls = []

    def respond(request):
        calls.append(request)
        return httpx.Response(200, json={
            "token": "test-bearer", "expired_at": (date.today() + timedelta(days=2)).isoformat(),
        })

    service = GeoService(settings, httpx.MockTransport(respond))
    with caplog.at_level(logging.INFO, logger="httpx"):
        assert await asyncio.gather(service.bearer(), service.bearer()) == ["test-bearer"] * 2
    assert len(calls) == 1
    assert calls[0].url.path == LOGIN_PATH
    assert dict(calls[0].url.params) == {"app_id": "test-app", "secret_key": "test-secret"}
    assert calls[0].content == b""
    assert "test-secret" not in caplog.text
    assert "test-bearer" not in json.dumps(service.token_status())
    # POSIX permission bits are not modelled on Windows (st_mode is always 0o666).
    if os.name != "nt":
        assert service.auth_cache.stat().st_mode & 0o077 == 0
    restarted = GeoService(settings, httpx.MockTransport(respond))
    assert await restarted.bearer() == "test-bearer"
    assert len(calls) == 1


async def test_rate_limit_persists_across_restart(settings):
    calls = []

    def respond(request):
        calls.append(request)
        return httpx.Response(429, headers={"Retry-After": "7200"})

    service = GeoService(settings, httpx.MockTransport(respond))
    with pytest.raises(FeedError):
        await service.bearer()
    restarted = GeoService(settings, httpx.MockTransport(respond))
    with pytest.raises(FeedError):
        await restarted.bearer()
    assert restarted.token_status()["state"] == "login_deferred"
    assert len(calls) == 1


async def test_public_lookup_uses_lng_and_excludes_unmapped_fields(settings):
    def respond(request):
        assert request.url.params["lng"] == "110.446"
        assert "authorization" not in request.headers
        return httpx.Response(200, json={"success": True, "data": {
            "kab_kota": "MAGELANG", "provinsi": "JAWA TENGAH",
            "earthquake": {"kelas": "Kategori uji", "namobj": "Keterangan uji", "id": 3},
            "tsunami": None, "private_field": "do not display",
        }})

    service = GeoService(settings, httpx.MockTransport(respond))
    rows = await service.lookup(-7.542, 110.446)
    assert len(rows) == 1
    assert rows[0]["title"] == "Kawasan rawan gempa · Kategori uji"
    assert rows[0]["status"] == "MAGELANG, JAWA TENGAH"
    assert "private_field" not in json.dumps(rows)


def test_earthquake_time_uses_upstream_timezone_and_unsigned_media_only():
    mapping = json.loads(EXAMPLE.read_text())["endpoints"]["earthquake"]
    rows = n.mapped({"data": [{
        "judul": "Kajian uji", "date": "2026-12-13 10:00:00", "time_zone": "WITA",
        "berpotensi_tsunami": False,
    }]}, mapping, "earthquake")
    assert rows[0]["time"] == "2026-12-13T02:00:00+00:00"
    assert rows[0]["tsunami"] == "Potensi tsunami pada kajian MAGMA: tidak"
    url = "https://vsi.esdm.go.id/data/api/public/data-feed/1/image"
    assert n.magma_link(url + "?size=small", image=True) is not None
    assert n.magma_link(url + "?size=small&token=secret", image=True) is None


async def test_two_gateway_instances_share_login_reservation(settings):
    started = asyncio.Event()
    finish = asyncio.Event()
    calls = []

    async def respond(request):
        calls.append(request)
        started.set()
        await finish.wait()
        return httpx.Response(200, json={
            "token": "test-bearer", "expired_at": (date.today() + timedelta(days=2)).isoformat(),
        })

    worker_a = GeoService(settings, httpx.MockTransport(respond))
    worker_b = GeoService(settings, httpx.MockTransport(respond))
    in_flight = asyncio.create_task(worker_a.bearer())
    try:
        await asyncio.wait_for(started.wait(), 2)
        with pytest.raises(FeedError):
            await worker_b.bearer()
    finally:
        finish.set()
        assert await in_flight == "test-bearer"
    assert await worker_b.bearer() == "test-bearer"
    assert len(calls) == 1
