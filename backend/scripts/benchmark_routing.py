"""Benchmark routing: bandingkan OSRM vs fallback.

Usage:
    python scripts/benchmark_routing.py --iter 20
"""

from __future__ import annotations

import argparse
import asyncio
import time

from app.db.session import async_session_factory, init_models
from app.domain.routing.engine import RoutingEngine
from app.domain.routing.safe_zone import SafePoint

SAMPLE_ORIGINS = [
    (-6.2, 106.8), (-0.9, 119.85), (5.55, 95.32), (-8.65, 115.2),
]


async def main(iters: int) -> None:
    await init_models()
    engine = RoutingEngine()
    async with async_session_factory() as session:
        from app.repositories.geo import TitikAmanRepository

        rows = await TitikAmanRepository(session).all_aktif()
        points = [
            SafePoint(id=r.id, nama=r.nama, jenis=r.jenis, lat=r.lat, lon=r.lon,
                      elevasi_m=r.elevasi_m, kapasitas=r.kapasitas)
            for r in rows
        ]
    if not points:
        print("Tidak ada titik aman; jalankan seed terlebih dahulu.")
        return
    for it in range(iters):
        origin = SAMPLE_ORIGINS[it % len(SAMPLE_ORIGINS)]
        t0 = time.perf_counter()
        routes = await engine.compute_routes(origin[0], origin[1], points[:10], mode="foot")
        dur = (time.perf_counter() - t0) * 1000
        src = routes[0].sumber if routes else "none"
        print(f"iter {it}: origin={origin} rute={len(routes)} sumber={src} {dur:.0f}ms")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--iter", type=int, default=10)
    asyncio.run(main(parser.parse_args().iter))
