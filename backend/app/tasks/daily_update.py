"""Task pembaruan harian: tarik data FDSN hari sebelumnya + evaluasi."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.config.logging_conf import get_logger
from app.config.settings import get_settings
from app.db.session import async_session_factory
from app.ingestion.pipeline import run_historical_fetch

log = get_logger(__name__)


async def daily_update() -> dict:
    """Ambil ISC/USGS/EMSC untuk 2 hari terakhir (melengkapi realtime)."""
    settings = get_settings()
    end = datetime.now(UTC)
    start = end - timedelta(days=2)
    hasil = {}
    async with async_session_factory() as session:
        for sumber, aktif in (
            ("ISC", settings.isc_enabled),
            ("USGS", settings.usgs_enabled),
            ("EMSC", settings.emsc_enabled),
        ):
            if not aktif:
                continue
            try:
                res = await run_historical_fetch(session, sumber, start, end)
                hasil[sumber] = {"diambil": res.diambil, "baru": res.baru}
            except Exception as e:  # noqa: BLE001
                await session.rollback()
                log.exception("daily_update_gagal", sumber=sumber)
                hasil[sumber] = {"error": str(e)}
    from app.tasks.evaluate_disaster import evaluate_pending

    await evaluate_pending(limit=200)
    log.info("daily_update_done", hasil=hasil)
    return hasil
