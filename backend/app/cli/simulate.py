"""Simulasi bencana via CLI.

Usage:
    python -m app.cli.simulate --skenario tsunami
    python -m app.cli.simulate --magnitudo 7.5 --lat -0.9 --lon 119.85
"""

from __future__ import annotations

import argparse
import asyncio

from app.config.logging_conf import configure_logging, get_logger
from app.db.session import async_session_factory, init_models
from app.schemas.admin import SimulasiIn
from app.services.simulation import run_simulation

log = get_logger(__name__)


async def main_async(args) -> None:
    await init_models()
    body = SimulasiIn(
        skenario=args.skenario,
        magnitudo=args.magnitudo,
        lat=args.lat,
        lon=args.lon,
        kedalaman_km=args.kedalaman,
        potensi_tsunami=args.tsunami,
    )
    async with async_session_factory() as session:
        result = await run_simulation(session, body)
    print(result)


def main() -> None:
    configure_logging()
    parser = argparse.ArgumentParser(description="Simulasi bencana")
    parser.add_argument("--skenario", default="gempa_m7",
                        choices=["gempa_m7", "tsunami", "gempa_kecil"])
    parser.add_argument("--magnitudo", type=float, default=None)
    parser.add_argument("--lat", type=float, default=None)
    parser.add_argument("--lon", type=float, default=None)
    parser.add_argument("--kedalaman", type=float, default=10.0)
    parser.add_argument("--tsunami", action="store_true")
    args = parser.parse_args()
    asyncio.run(main_async(args))


if __name__ == "__main__":
    main()
