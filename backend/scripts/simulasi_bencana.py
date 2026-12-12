"""Skrip simulasi bencana (produksi/demo).

Contoh:
    python scripts/simulasi_bencana.py --skenario tsunami
    python scripts/simulasi_bencana.py --magnitudo 7.5 --lat -0.9 --lon 119.85 --tsunami
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.session import async_session_factory, init_models  # noqa: E402
from app.schemas.admin import SimulasiIn  # noqa: E402
from app.services.simulation import run_simulation  # noqa: E402


async def main(args) -> None:
    await init_models()
    body = SimulasiIn(
        skenario=args.skenario, magnitudo=args.magnitudo, lat=args.lat,
        lon=args.lon, kedalaman_km=args.kedalaman, potensi_tsunami=args.tsunami,
    )
    async with async_session_factory() as session:
        result = await run_simulation(session, body)
    print("Hasil simulasi:", result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--skenario", default="gempa_m7", choices=["gempa_m7", "tsunami", "gempa_kecil"])
    parser.add_argument("--magnitudo", type=float, default=None)
    parser.add_argument("--lat", type=float, default=None)
    parser.add_argument("--lon", type=float, default=None)
    parser.add_argument("--kedalaman", type=float, default=10.0)
    parser.add_argument("--tsunami", action="store_true")
    asyncio.run(main(parser.parse_args()))
