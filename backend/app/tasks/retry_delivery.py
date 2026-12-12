"""Task retry delivery alert yang gagal (dengan backoff)."""

from __future__ import annotations

from sqlalchemy import select

from app.config.logging_conf import get_logger
from app.config.settings import get_settings
from app.db.session import async_session_factory
from app.models.alert import AlertDelivery

log = get_logger(__name__)


async def retry_failed_deliveries(max_attempts: int | None = None) -> int:
    settings = get_settings()
    max_attempts = max_attempts or settings.alert_max_retries
    retried = 0
    async with async_session_factory() as session:
        rows = (
            await session.scalars(
                select(AlertDelivery).where(
                    AlertDelivery.status == "gagal",
                    AlertDelivery.percobaan < max_attempts,
                )
            )
        ).all()
        for d in rows:
            d.percobaan += 1
            # di sini panggilan ke dispatcher per kanal; ringkas: tandai pending ulang
            d.status = "pending"
            retried += 1
        await session.commit()
    log.info("retry_delivery_done", jumlah=retried)
    return retried
