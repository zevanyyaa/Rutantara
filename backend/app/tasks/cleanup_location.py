"""Task pembersihan lokasi expired."""

from __future__ import annotations

from app.config.logging_conf import get_logger
from app.db.session import async_session_factory
from app.repositories.lokasi import LokasiRepository

log = get_logger(__name__)


async def cleanup_expired_locations() -> int:
    async with async_session_factory() as session:
        n = await LokasiRepository(session).purge_expired()
        await session.commit()
    log.info("cleanup_locations_done", dihapus=n)
    return n


async def purge_all_locations() -> int:
    """Hapus semua posisi live (mis. saat sistem dinyatakan aman)."""
    async with async_session_factory() as session:
        n = await LokasiRepository(session).purge_all()
        await session.commit()
    log.info("purge_all_locations_done", dihapus=n)
    return n
