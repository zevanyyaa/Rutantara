"""Scheduler APScheduler untuk task periodik (proses terpisah)."""

from __future__ import annotations

import asyncio

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from app.config.logging_conf import configure_logging, get_logger
from app.config.settings import get_settings

configure_logging()
log = get_logger(__name__)
settings = get_settings()


async def _poll_all():
    from app.tasks.realtime_poll import poll_all_realtime

    try:
        await poll_all_realtime()
    except Exception:  # noqa: BLE001
        log.exception("scheduler_poll_gagal")


async def _evaluate():
    from app.tasks.evaluate_disaster import evaluate_pending

    try:
        await evaluate_pending()
    except Exception:  # noqa: BLE001
        log.exception("scheduler_evaluate_gagal")


async def _daily():
    from app.tasks.daily_update import daily_update

    try:
        await daily_update()
    except Exception:  # noqa: BLE001
        log.exception("scheduler_daily_gagal")


async def _cleanup():
    from app.tasks.cleanup_location import cleanup_expired_locations
    from app.tasks.retention_purge import purge_completed_disaster_locations
    from app.tasks.retry_delivery import retry_failed_deliveries

    try:
        await cleanup_expired_locations()
        await purge_completed_disaster_locations()
        await retry_failed_deliveries()
    except Exception:  # noqa: BLE001
        log.exception("scheduler_cleanup_gagal")


async def _scheduled_alerts():
    from app.tasks.send_alert import process_scheduled_alerts

    try:
        await process_scheduled_alerts()
    except Exception:  # noqa: BLE001
        log.exception("scheduler_alert_gagal")


async def _daily_report():
    from app.tasks.report_daily import report_daily

    try:
        await report_daily()
    except Exception:  # noqa: BLE001
        log.exception("scheduler_report_gagal")


def build_scheduler() -> AsyncIOScheduler:
    sched = AsyncIOScheduler(timezone=settings.scheduler_timezone)
    sched.add_job(_poll_all, IntervalTrigger(seconds=settings.bmkg_poll_seconds), id="poll_realtime")
    sched.add_job(_evaluate, IntervalTrigger(seconds=30), id="evaluate_disaster")
    sched.add_job(_cleanup, IntervalTrigger(minutes=10), id="cleanup")
    sched.add_job(_scheduled_alerts, IntervalTrigger(minutes=1), id="scheduled_alerts")
    sched.add_job(
        _daily, CronTrigger(hour=settings.daily_update_hour, minute=0), id="daily_update"
    )
    sched.add_job(
        _daily_report, CronTrigger(hour=7, minute=0), id="daily_report"
    )
    return sched


async def main() -> None:
    sched = build_scheduler()
    sched.start()
    log.info("scheduler_started", jobs=[j.id for j in sched.get_jobs()])
    try:
        while True:
            await asyncio.sleep(3600)
    except (KeyboardInterrupt, SystemExit):
        sched.shutdown()
        log.info("scheduler_stopped")


if __name__ == "__main__":
    asyncio.run(main())
