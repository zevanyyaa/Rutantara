"""Pipeline ingesti: fetch -> filter -> normalize -> dedup -> persist -> event."""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.constants import Sumber
from app.config.logging_conf import get_logger
from app.config.settings import get_settings
from app.core.events import EV_GEMPA_BARU, EV_GEMPA_UPDATE, bus
from app.domain.geo.wilayah import classify
from app.ingestion.dedup import dedup_events
from app.ingestion.fetchers.bmkg import BMKGFetcher
from app.ingestion.fetchers.fdsn import EMSCFetcher, ISCFetcher, USGSFetcher
from app.ingestion.fetchers.usgs_feed import USGSFeedFetcher
from app.ingestion.geo_filter import filter_events
from app.ingestion.normalize import NormalizedEvent, RawEvent, normalize_event
from app.repositories.gempa import GempaRepository
from app.repositories.sumber import SumberRepository

log = get_logger(__name__)


@dataclass
class PipelineResult:
    sumber: str
    diambil: int = 0
    lolos_filter: int = 0
    baru: int = 0
    diperbarui: int = 0
    duplikat: int = 0
    errori: int = 0
    durasi_detik: float = 0.0
    events: list[NormalizedEvent] = field(default_factory=list)


def get_fetcher(sumber: str):
    match sumber:
        case "ISC":
            return ISCFetcher()
        case "USGS":
            return USGSFetcher()
        case "EMSC":
            return EMSCFetcher()
        case "BMKG":
            return BMKGFetcher()
        case "USGS_FEED":
            return USGSFeedFetcher()
    raise ValueError(f"Fetcher tidak dikenal: {sumber}")


async def _process_raw_events(
    session: AsyncSession,
    raw_events: list[RawEvent],
    sumber_label: str,
    realtime: bool,
) -> PipelineResult:
    start = time.perf_counter()
    result = PipelineResult(sumber=sumber_label, diambil=len(raw_events))
    sumber_repo = SumberRepository(session)
    gempa_repo = GempaRepository(session)

    # 1. geo filter
    kept = filter_events(raw_events)
    result.lolos_filter = len(kept)

    # 2. normalize + klasifikasi wilayah
    normalized: list[NormalizedEvent] = []
    for raw in kept:
        wilayah = classify(raw.lon, raw.lat, raw.lokasi)
        normalized.append(normalize_event(raw, wilayah=wilayah, is_realtime=realtime))

    # 3. dedup internal batch
    dedup_result = dedup_events(normalized)
    kanonik = dedup_result.kanonik

    # Serialize deduplication and insertion across pollers and backfills.
    dialect = session.get_bind().dialect.name
    if dialect == "postgresql":
        await session.execute(text("SELECT pg_advisory_xact_lock(hashtext('rutantara:ingestion'))"))
    elif dialect == "sqlite" and not session.in_transaction():
        await session.execute(text("BEGIN IMMEDIATE"))

    notifications = []
    for ev in kanonik:
        existing = await gempa_repo.find_duplicate(ev)
        if existing is not None:
            if Sumber.priority(ev.sumber, realtime) < Sumber.priority(
                existing.sumber, existing.is_realtime
            ):
                await gempa_repo.update_from_event(existing, ev)
                result.diperbarui += 1
                notifications.append(
                    (EV_GEMPA_UPDATE, {"gempa_id": existing.id, "sumber": ev.sumber})
                )
            else:
                result.duplikat += 1
            continue

        gempa = await gempa_repo.add(ev)
        result.baru += 1
        notifications.append(
            (EV_GEMPA_BARU, {
                "gempa_id": gempa.id,
                "sumber": ev.sumber,
                "magnitudo": ev.magnitudo,
                "lat": ev.lat,
                "lon": ev.lon,
                "wilayah": ev.wilayah,
                "lokasi": ev.lokasi,
                "waktu_utc": ev.waktu_utc.isoformat(),
                "potensi_tsunami": ev.potensi_tsunami,
            })
        )
        result.events.append(ev)

    await sumber_repo.mark_success(sumber_label, len(raw_events))
    await session.commit()
    for tipe, data in notifications:
        await bus.publish(tipe, data)
    result.durasi_detik = round(time.perf_counter() - start, 2)
    return result


async def run_historical_fetch(
    session: AsyncSession,
    sumber: str,
    start,
    end,
) -> PipelineResult:
    fetcher = get_fetcher(sumber)
    sumber_repo = SumberRepository(session)
    try:
        raw = await fetcher.fetch(start, end)
    except Exception as exc:  # noqa: BLE001
        await sumber_repo.mark_error(sumber, str(exc))
        await session.commit()
        log.exception("fetch_historis_gagal", sumber=sumber)
        return PipelineResult(sumber=sumber, errori=1)
    finally:
        await fetcher.close()
    return await _process_raw_events(session, raw, sumber, realtime=False)


async def run_bmkg_realtime(session: AsyncSession) -> PipelineResult:
    fetcher = BMKGFetcher()
    sumber_repo = SumberRepository(session)
    try:
        raw = await fetcher.fetch_realtime()
    except Exception as exc:  # noqa: BLE001
        await sumber_repo.mark_error("BMKG", str(exc))
        await session.commit()
        return PipelineResult(sumber="BMKG", errori=1)
    finally:
        await fetcher.close()
    return await _process_raw_events(session, raw, "BMKG", realtime=True)


async def run_usgs_feed_realtime(session: AsyncSession) -> PipelineResult:
    fetcher = USGSFeedFetcher()
    try:
        raw = await fetcher.fetch_realtime()
    except Exception:  # noqa: BLE001
        return PipelineResult(sumber="USGS_FEED", errori=1)
    finally:
        await fetcher.close()
    return await _process_raw_events(session, raw, "USGS", realtime=True)


async def run_fdsn_realtime(session: AsyncSession, lookback_hours: int = 24) -> list[PipelineResult]:
    """Realtime FDSN (USGS & EMSC) sesuai flag enabled di pengaturan."""
    from datetime import UTC, datetime, timedelta

    s = get_settings()
    end = datetime.now(UTC)
    start = end - timedelta(hours=lookback_hours)
    results: list[PipelineResult] = []
    for sumber, aktif in (("USGS", s.usgs_enabled), ("EMSC", s.emsc_enabled)):
        if not aktif:
            continue
        res = await run_historical_fetch(session, sumber, start, end)
        results.append(res)
    return results
