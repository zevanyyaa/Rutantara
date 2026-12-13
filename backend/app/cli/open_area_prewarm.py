"""Isi cache OSM ruang terbuka untuk kota rawan gempa sebelum dibutuhkan.

Setelah gempa besar, server Overpass publik sering penuh. Petak yang sudah
tersimpan tetap dipakai (walau kedaluwarsa) saat Overpass gagal, jadi
pencarian ruang terbuka di kota-kota ini tetap jalan.

Usage (from backend/):
    python -m app.cli.open_area_prewarm [--radius-km 2] [--delay 3]
"""
from __future__ import annotations

import argparse
import asyncio
import math

from app.domain.routing.open_area import _TILE_DEG, get_open_area_fetcher, osm_tile

KOTA = {
    "Padang": (-0.9471, 100.4172),
    "Palu": (-0.8917, 119.8707),
    "Bengkulu": (-3.7928, 102.2608),
    "Jakarta": (-6.1754, 106.8272),
    "Yogyakarta": (-7.7956, 110.3695),
}


def petak_kota(lat: float, lon: float, radius_km: float) -> list[tuple[float, float]]:
    """Pusat petak cache yang menutupi lingkaran radius_km di sekitar titik."""
    n = math.ceil(radius_km / (_TILE_DEG * 111.0))
    pusat = osm_tile(lat, lon)
    return [osm_tile(pusat[0] + i * _TILE_DEG, pusat[1] + j * _TILE_DEG)
            for i in range(-n, n + 1) for j in range(-n, n + 1) if i * i + j * j <= n * n]


async def prewarm(radius_km: float, delay: float) -> None:
    fetcher = get_open_area_fetcher()
    for nama, (lat, lon) in KOTA.items():
        petak = petak_kota(lat, lon, radius_km)
        ok = 0
        for plat, plon in petak:
            if await fetcher.fetch(plat, plon) is not None:
                ok += 1
            await asyncio.sleep(delay)  # Overpass publik: jangan membanjiri
        print(f"{nama}: {ok}/{len(petak)} petak tersimpan", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Isi cache OSM ruang terbuka kota rawan")
    parser.add_argument("--radius-km", type=float, default=2.0)
    parser.add_argument("--delay", type=float, default=3.0, help="jeda antar petak (detik)")
    args = parser.parse_args()
    asyncio.run(prewarm(args.radius_km, args.delay))


if __name__ == "__main__":
    main()
