"""Task kirim alert terjadwal."""

from __future__ import annotations

from app.config.logging_conf import get_logger
from app.db.session import async_session_factory
from app.repositories.alert import AlertRepository
from app.services.alert import AlertService

log = get_logger(__name__)


async def process_scheduled_alerts() -> int:
    count = 0
    async with async_session_factory() as session:
        repo = AlertRepository(session)
        due = await repo.pending_scheduled()
        svc = AlertService(session)
        for alert in due:
            try:
                await svc.kirim(alert)
                count += 1
            except Exception:  # noqa: BLE001
                log.exception("send_scheduled_alert_gagal", alert_id=alert.id)
    log.info("scheduled_alerts_sent", jumlah=count)
    return count
