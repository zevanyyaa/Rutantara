"""Purge lokasi / data sesuai retensi.

Usage:
    python -m app.cli.purge --lokasi --expired
    python -m app.cli.purge --lokasi --semua
"""

from __future__ import annotations

import argparse
import asyncio

from app.config.logging_conf import configure_logging
from app.db.session import init_models


async def main_async(args) -> None:
    await init_models()
    from app.tasks.cleanup_location import cleanup_expired_locations, purge_all_locations
    from app.tasks.retention_purge import purge_completed_disaster_locations

    if args.semua:
        n = await purge_all_locations()
        print(f"Semua lokasi live dihapus: {n}")
    elif args.expired:
        n = await cleanup_expired_locations()
        print(f"Lokasi expired dihapus: {n}")
    if args.retensi:
        n = await purge_completed_disaster_locations()
        print(f"Lokasi bencana selesai dihapus: {n}")


def main() -> None:
    configure_logging()
    parser = argparse.ArgumentParser(description="Purge data retensi")
    parser.add_argument("--semua", action="store_true")
    parser.add_argument("--expired", action="store_true")
    parser.add_argument("--retensi", action="store_true")
    args = parser.parse_args()
    asyncio.run(main_async(args))


if __name__ == "__main__":
    main()
