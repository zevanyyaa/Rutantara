"""Impor gempa dari CSV (format FDSN text/CSV) ke DB.

Usage:
    python -m app.cli.import_csv --file data.csv --sumber USGS
"""

from __future__ import annotations

import argparse
import asyncio
from pathlib import Path

from app.config.logging_conf import configure_logging, get_logger
from app.db.session import async_session_factory, init_models
from app.domain.geo.wilayah import classify
from app.ingestion.geo_filter import filter_events
from app.ingestion.normalize import normalize_event
from app.ingestion.parsers.fdsn_text import parse_fdsn_text
from app.repositories.gempa import GempaRepository

log = get_logger(__name__)


async def main_async(args) -> None:
    await init_models()
    body = Path(args.file).read_text(encoding="utf-8")
    raw = parse_fdsn_text(body, args.sumber)
    kept = filter_events(raw)
    async with async_session_factory() as session:
        repo = GempaRepository(session)
        added = 0
        for r in kept:
            norm = normalize_event(r, wilayah=classify(r.lon, r.lat, r.lokasi))
            if await repo.find_duplicate(norm):
                continue
            await repo.add(norm)
            added += 1
        await session.commit()
    print(f"Diimpor {added} gempa dari {args.file} (lolos filter {len(kept)}/{len(raw)})")


def main() -> None:
    configure_logging()
    parser = argparse.ArgumentParser(description="Impor gempa dari CSV FDSN")
    parser.add_argument("--file", required=True)
    parser.add_argument("--sumber", default="USGS")
    args = parser.parse_args()
    asyncio.run(main_async(args))


if __name__ == "__main__":
    main()
