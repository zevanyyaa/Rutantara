"""Task evaluasi bencana untuk gempa yang belum dievaluasi."""

from __future__ import annotations

from app.config.logging_conf import get_logger
from app.db.session import async_session_factory
from app.repositories.gempa import GempaRepository
from app.services.bencana import BencanaService

log = get_logger(__name__)


async def evaluate_pending(limit: int = 50) -> list[str]:
    evaluated: list[str] = []
    async with async_session_factory() as session:
        repo = GempaRepository(session)
        pending = await repo.unprocessed(limit=limit)
        svc = BencanaService(session)
        for gempa in pending:
            try:
                bencana = await svc.evaluate_gempa(gempa)
                if bencana:
                    evaluated.append(bencana.id)
            except Exception:  # noqa: BLE001
                log.exception("evaluate_gempa_gagal", gempa_id=gempa.id)
        await session.commit()
        if berakhir := await svc.akhiri_kedaluwarsa():
            log.info("bencana_berakhir_otomatis", jumlah=berakhir)
    log.info("evaluate_pending_done", jumlah=len(evaluated))
    return evaluated
