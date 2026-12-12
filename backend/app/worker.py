"""Worker ARQ untuk task antrean (proses terpisah).

Jalankan: python -m app.worker
"""

from __future__ import annotations

import asyncio

from app.config.logging_conf import configure_logging, get_logger
from app.config.settings import get_settings

configure_logging()
log = get_logger(__name__)
settings = get_settings()


async def task_backfill(ctx, sumber: str, start: str, end: str) -> dict:
    from datetime import datetime

    from app.db.session import async_session_factory
    from app.ingestion.backfill.runner import run_backfill

    async with async_session_factory() as session:
        return await run_backfill(
            session, sumber, datetime.fromisoformat(start), datetime.fromisoformat(end)
        )


async def task_send_alert(ctx, alert_id: str) -> dict:
    from app.db.session import async_session_factory
    from app.repositories.alert import AlertRepository
    from app.services.alert import AlertService

    async with async_session_factory() as session:
        alert = await AlertRepository(session).get(alert_id)
        if alert is None:
            return {"error": "alert tidak ditemukan"}
        return await AlertService(session).kirim(alert)


async def task_poll(ctx) -> dict:
    from app.tasks.realtime_poll import poll_all_realtime

    return await poll_all_realtime()


async def main() -> None:
    try:
        from arq.connections import RedisSettings
        from arq.worker import Worker
    except ImportError:
        log.error("arq_tidak_tersedia")
        return

    redis_settings = RedisSettings.from_dsn(settings.redis_url)

    async def startup(ctx):
        log.info("worker_started")

    async def shutdown(ctx):
        log.info("worker_stopped")

    worker = Worker(
        [task_backfill, task_send_alert, task_poll],
        redis_settings=redis_settings,
        on_startup=startup,
        on_shutdown=shutdown,
    )
    await worker.async_run()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
