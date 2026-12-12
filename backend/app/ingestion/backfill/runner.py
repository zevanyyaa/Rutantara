"""Runner backfill: jalankan jendela berurutan dengan resume."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.config.logging_conf import get_logger
from app.ingestion.backfill.planner import plan_windows
from app.ingestion.backfill.progress import BackfillProgress
from app.ingestion.pipeline import run_historical_fetch

log = get_logger(__name__)


async def run_backfill(
    session: AsyncSession,
    sumber: str,
    start: datetime,
    end: datetime,
    chunk_days: int = 30,
    resume: bool = True,
) -> dict:
    """Jalankan backfill untuk satu sumber. Aman diulang (idempotent)."""
    windows = plan_windows(start, end, chunk_days=chunk_days)
    progress = BackfillProgress(sumber)
    total_baru = 0
    total_diambil = 0
    diproses = 0

    for window in windows:
        if resume and progress.is_done(window.label):
            continue
        result = await run_historical_fetch(session, sumber, window.start, window.end)
        # commit per jendela supaya progres tersimpan
        await session.commit()
        total_baru += result.baru
        total_diambil += result.diambil
        diproses += 1
        progress.mark_done(window.label, result.baru, window.end)
        log.info(
            "backfill_window_done",
            sumber=sumber,
            window=window.label,
            diambil=result.diambil,
            baru=result.baru,
        )

    return {
        "sumber": sumber,
        "jendela_total": len(windows),
        "jendela_diproses": diproses,
        "event_diambil": total_diambil,
        "event_baru": total_baru,
    }


async def resume_backfill(
    session: AsyncSession,
    sumber: str,
    end: datetime,
    chunk_days: int = 30,
) -> dict:
    """Lanjutkan dari titik terakhir yang tersimpan."""
    progress = BackfillProgress(sumber)
    last = progress.last_end
    from app.ingestion.backfill.planner import default_start_year

    start = last or datetime(default_start_year(), 1, 1)
    return await run_backfill(session, sumber, start, end, chunk_days=chunk_days)
