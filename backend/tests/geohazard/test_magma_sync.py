import json
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import httpx
from pydantic import SecretStr

from app.domain.geohazard.magma_store import WIB
from app.domain.geohazard.magma_sync import sync_magma
from app.domain.geohazard.service import GeoService

EXAMPLE = Path(__file__).resolve().parents[2] / "config" / "magma.example.json"


def gateway(tmp_path, names, respond):
    config = json.loads(EXAMPLE.read_text())
    config["endpoints"] = {name: {**config["endpoints"][name], "public_display": True} for name in names}
    path = tmp_path / "magma.json"
    path.write_text(json.dumps(config))
    settings = SimpleNamespace(data_dir=tmp_path, magma_config_path=str(path), magma_app_id="fixture",
                               magma_bearer_token=SecretStr("fixture-bearer"), geohazard_cache_enabled=False)
    return GeoService(settings, httpx.MockTransport(respond))


def earthquake(id_, title, day):
    return {"id": id_, "judul": title, "date": f"{day} 00:15:00", "time_zone": "WIB",
            "latitude": -6.5, "longitude": 107, "pelapor": "Private Author"}


async def test_catalog_import_resumes_and_later_updates_existing_ids(tmp_path):
    today = datetime.now(WIB).date()
    yesterday = (today - timedelta(days=1)).isoformat()
    calls = []
    interrupt = True
    title = "Kajian terbaru"

    def respond(request):
        assert request.url.path == "/data/api/v2/earthquake-tsunami/filter"
        assert request.headers["authorization"] == "Bearer fixture-bearer"
        params = request.url.params
        calls.append(dict(params))
        page = int(params["page"])
        if "start_date" in params:
            rows, last = [earthquake("latest", title, today.isoformat())], 1
        elif page == 1:
            assert params["end_date"] == yesterday
            rows, last = [earthquake("old-1", "Kajian historis A", "2023-01-01")], 2
        else:
            assert params["end_date"] == yesterday
            if interrupt:
                return httpx.Response(503)
            rows, last = [earthquake("old-2", "Kajian historis B", "2022-01-01")], 2
        return httpx.Response(200, json={"data": rows, "meta": {"current_page": page, "last_page": last},
                                         "links": {"next": "https://example.test/no"}})

    service = gateway(tmp_path, ["earthquake"], respond)
    assert (await service.magma("earthquake"))["state"] == "loading"
    assert calls == []
    await sync_magma(service)
    await sync_magma(service)
    key = service.disk_key("magma:earthquake")
    failed = service.magma_store.state(key + ":history")
    assert failed["page"] == 2 and failed["next_run"] > 0
    assert len(calls) == 3

    interrupt = False
    restarted = gateway(tmp_path, ["earthquake"], respond)
    await sync_magma(restarted)
    assert len(calls) == 3
    restarted.magma_store.save(key + ":history", {**failed, "next_run": 0})
    await sync_magma(restarted)
    await sync_magma(restarted)
    assert [p["page"] for p in calls] == ["1", "1", "2", "2"]
    archive = await restarted.magma_archive("earthquake", "2022-01-01", "2022-01-01", "HISTORIS", 6, 0)
    assert archive["backfill_complete"] is True
    assert archive["total"] == 1
    assert archive["data"][0]["id"] == "magma:earthquake:old-2"

    title = "Kajian terbaru diperbarui"
    current = restarted.magma_store.state(key)
    restarted.magma_store.save(key, {**current, "next_run": 0})
    await sync_magma(restarted)
    assert calls[-1]["start_date"] == (today - timedelta(days=7)).isoformat()
    archive = await restarted.magma_archive("earthquake", None, None, "", 2, 0)
    assert archive["total"] == 3
    assert [row["title"] for row in archive["data"]] == [title, "Kajian historis A"]
    assert b"Private Author" not in restarted.magma_store.path.read_bytes()
    assert len(calls) == 5


async def test_volcano_history_is_per_code_and_uses_notice_number(tmp_path):
    calls = []
    report = {"gunung_api": {"code": "KRA", "nama": "Krakatau"},
              "laporan_terakhir": {"noticenumber": "202607141200", "tanggal": "2026-07-14"}}

    def respond(request):
        calls.append(request.url.path)
        if request.url.path.endswith("/filter"):
            assert request.url.params["code"] == "KRA"
            assert request.url.params["start_date"] == "2015-05-01"
            # Upstream answers 422 "Date must be before today" otherwise.
            assert request.url.params["end_date"] < datetime.now(WIB).date().isoformat()
            older = {**report, "laporan_terakhir": {"noticenumber": "202607121200", "tanggal": "2026-07-12"}}
            return httpx.Response(200, json={"data": [report, older], "current_page": 1, "last_page": 1})
        return httpx.Response(200, json=[report])

    service = gateway(tmp_path, ["volcano"], respond)
    await sync_magma(service)
    await sync_magma(service)
    assert len(calls) == 2
    result = await service.magma_archive("volcano", None, None, "", 6, 0)
    assert result["backfill_complete"] is True
    assert result["total"] == 2
    assert result["data"][0]["id"] == "magma:volcano:KRA:202607141200"
    assert len((await service.magma("volcano"))["data"]) == 1


async def test_worker_lock_and_provider_retry_after_apply_across_instances(tmp_path):
    calls = []

    def respond(request):
        calls.append(request.url.path)
        return httpx.Response(429, headers={"Retry-After": "7200"})

    one = gateway(tmp_path, ["earthquake", "landslide"], respond)
    two = gateway(tmp_path, ["earthquake", "landslide"], respond)
    with one.magma_store.worker() as acquired:
        assert acquired
        await sync_magma(two)
    assert calls == []
    await sync_magma(one)
    await sync_magma(two)
    assert len(calls) == 1
    assert (await two.magma("landslide"))["state"] == "unavailable"


async def test_empty_current_window_completes(tmp_path):
    """MAGMA returns last_page 0 for a window without events; that must not count as a failure."""
    def respond(request):
        params = request.url.params
        if "start_date" not in params:  # history: one page, done
            return httpx.Response(200, json={"data": [], "meta": {"current_page": 1, "last_page": 1}})
        return httpx.Response(200, json={"data": [], "meta": {"current_page": 1, "last_page": 0, "total": 0}})

    service = gateway(tmp_path, ["earthquake"], respond)
    await sync_magma(service)
    await sync_magma(service)
    state = service.magma_store.state(service.disk_key("magma:earthquake"))
    assert "error" not in state
    assert state["through"] == datetime.now(WIB).date().isoformat()


async def test_var_backfill_cli_pages_through_and_finishes(tmp_path):
    from app.cli.magma_var_backfill import backfill_var

    def report(n):
        return {"gunung_api": {"code": "KRA", "nama": "Krakatau"},
                "laporan_terakhir": {"noticenumber": f"2026071{n}1200", "tanggal": f"2026-07-1{n}"}}

    def respond(request):
        if request.url.path.endswith("/filter"):
            page = int(request.url.params["page"])
            return httpx.Response(200, json={"data": [report(page)], "current_page": page, "last_page": 3})
        return httpx.Response(200, json=[report(9)])

    service = gateway(tmp_path, ["volcano"], respond)
    await sync_magma(service)  # worker fills the volcano list (heads) and fetches page 1
    assert await backfill_var(service, rate=1000, log=lambda m: None) is True
    result = await service.magma_archive("volcano", None, None, "", 10, 0)
    assert result["backfill_complete"] is True
    ids = {row["id"] for row in result["data"]}
    # 3 history pages plus the latest-report snapshot the worker archives.
    assert {f"magma:volcano:KRA:2026071{n}1200" for n in (1, 2, 3)} <= ids
    assert result["total"] == 4
