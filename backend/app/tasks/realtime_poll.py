"""Task poll realtime (BMKG, USGS feed, FDSN)."""

from __future__ import annotations

import time

from app.config.logging_conf import get_logger
from app.config.settings import get_settings
from app.db.session import async_session_factory
from app.ingestion.pipeline import (
    run_bmkg_realtime,
    run_fdsn_realtime,
    run_usgs_feed_realtime,
)
from app.utils.metrics import EVENTS_INGESTED, POLL_LATENCY, SOURCE_STATUS

log = get_logger(__name__)


async def poll_bmkg() -> dict:
    async with async_session_factory() as session:
        start = time.perf_counter()
        result = await run_bmkg_realtime(session)
        latency = time.perf_counter() - start
        POLL_LATENCY.labels(sumber="BMKG").observe(latency)
        EVENTS_INGESTED.labels(sumber="BMKG").inc(result.baru)
        SOURCE_STATUS.labels(sumber="BMKG").set(0 if result.errori else 1)
        log.info("poll_bmkg_done", baru=result.baru, diambil=result.diambil)
        return {"sumber": "BMKG", "baru": result.baru, "diambil": result.diambil}


async def poll_usgs_feed() -> dict:
    async with async_session_factory() as session:
        start = time.perf_counter()
        result = await run_usgs_feed_realtime(session)
        latency = time.perf_counter() - start
        POLL_LATENCY.labels(sumber="USGS_FEED").observe(latency)
        EVENTS_INGESTED.labels(sumber="USGS_FEED").inc(result.baru)
        return {"sumber": "USGS_FEED", "baru": result.baru}


async def poll_fdsn_realtime() -> list[dict]:
    settings = get_settings()
    async with async_session_factory() as session:
        results = await run_fdsn_realtime(
            session, lookback_hours=settings.realtime_fdsn_lookback_hours
        )
        return [{"sumber": r.sumber, "diambil": r.diambil, "baru": r.baru} for r in results]


async def poll_all_realtime() -> dict:
    s = get_settings()
    out = {}
    if s.bmkg_enabled:
        try:
            out["bmkg"] = await poll_bmkg()
        except Exception as e:  # noqa: BLE001
            log.exception("poll_bmkg_gagal")
            out["bmkg"] = {"error": str(e)}
    # USGS feed cepat (all_hour) — utama realtime bila BMKG nonaktif
    try:
        out["usgs_feed"] = await poll_usgs_feed()
    except Exception as e:  # noqa: BLE001
        log.exception("poll_usgs_feed_gagal")
        out["usgs_feed"] = {"error": str(e)}
    if s.realtime_fdsn_enabled and (s.usgs_enabled or s.emsc_enabled):
        try:
            out["fdsn"] = await poll_fdsn_realtime()
        except Exception as e:  # noqa: BLE001
            log.exception("poll_fdsn_gagal")
            out["fdsn"] = {"error": str(e)}
    return out
