"""Backfill historis dari katalog FDSN dengan resume.

Usage:
    python -m app.cli.backfill --start 1900-01-01 --end 2024-12-31 --sumber ISC USGS EMSC
    python -m app.cli.backfill --start 2000-01-01 --resume
"""

from __future__ import annotations

import argparse
import asyncio
from datetime import UTC, datetime

from app.config.logging_conf import configure_logging, get_logger
from app.db.session import async_session_factory, init_models
from app.ingestion.backfill.runner import resume_backfill, run_backfill

log = get_logger(__name__)


async def main_async(args) -> None:
    await init_models()
    start = datetime.fromisoformat(args.start).replace(tzinfo=UTC)
    end = (
        datetime.fromisoformat(args.end).replace(tzinfo=UTC)
        if args.end
        else datetime.now(UTC)
    )
    sumber_list = args.sumber
    async with async_session_factory() as session:
        for sumber in sumber_list:
            log.info("backfill_mulai", sumber=sumber, start=str(start), end=str(end))
            if args.resume:
                result = await resume_backfill(session, sumber, end)
            else:
                result = await run_backfill(session, sumber, start, end)
            print(f"[{sumber}] {result}")


def main() -> None:
    configure_logging()
    parser = argparse.ArgumentParser(description="Backfill gempa historis")
    parser.add_argument("--start", default="1900-01-01")
    parser.add_argument("--end", default=None)
    parser.add_argument("--sumber", nargs="+", default=["USGS", "EMSC"])
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    asyncio.run(main_async(args))


if __name__ == "__main__":
    main()
