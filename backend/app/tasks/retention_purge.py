"""Task retensi: hapus lokasi untuk bencana yang sudah selesai lama."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.config.logging_conf import get_logger
from app.config.settings import get_settings
from app.db.session import async_session_factory
from app.models.bencana import Bencana
from app.repositories.lokasi import LokasiRepository

log = get_logger(__name__)


async def purge_completed_disaster_locations() -> int:
    settings = get_settings()
    cutoff = datetime.now(UTC) - timedelta(hours=settings.live_location_retention_hours)
    total = 0
    async with async_session_factory() as session:
        rows = (
            await session.scalars(
                select(Bencana).where(
                    Bencana.status == "selesai",
                    Bencana.selesai_pada.is_not(None),
                    Bencana.selesai_pada <= cutoff,
                )
            )
        ).all()
        repo = LokasiRepository(session)
        for b in rows:
            total += await repo.purge_for_bencana(b.id)
        await session.commit()
    log.info("retention_purge_done", dihapus=total)
    return total
