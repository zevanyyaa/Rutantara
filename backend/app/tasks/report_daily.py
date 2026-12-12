"""Task laporan harian (ringkasan operasional)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select

from app.config.logging_conf import get_logger
from app.db.session import async_session_factory
from app.models.gempa import Gempa
from app.repositories.alert import AlertRepository
from app.repositories.bencana import BencanaRepository
from app.repositories.laporan import LaporanRepository

log = get_logger(__name__)


async def report_daily() -> dict:
    now = datetime.now(UTC)
    day_ago = now - timedelta(days=1)
    async with async_session_factory() as session:
        total = await session.scalar(
            select(func.count(Gempa.id)).where(Gempa.waktu_utc >= day_ago)
        ) or 0
        max_mag = await session.scalar(
            select(func.max(Gempa.magnitudo)).where(Gempa.waktu_utc >= day_ago)
        )
        bencana = await BencanaRepository(session).aktif()
        laporan = await LaporanRepository(session).count_by_status()
        alerts = await AlertRepository(session).list_alerts(limit=20)
        ringkasan = {
            "tanggal": day_ago.date().isoformat(),
            "gempa_24_jam": int(total),
            "gempa_terbesar": float(max_mag) if max_mag else 0.0,
            "bencana_aktif": len(bencana),
            "laporan": laporan,
            "alert_terkirim": sum(1 for a in alerts if a.status == "terkirim"),
        }
    log.info("report_daily", **ringkasan)
    return ringkasan
