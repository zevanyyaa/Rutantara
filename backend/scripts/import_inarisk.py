"""Impor zona rawan (InaRISK/BNPB) ke tabel zona.

Menerima GeoJSON zona rawan gempa/tsunami hasil ekspor InaRISK atau BNPB.
Usage:
    python scripts/import_inarisk.py --file data/geo/zona_tsunami.geojson --jenis tsunami
"""

from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

from app.db.session import async_session_factory, init_models
from app.models.geo import Zona


async def main_async(path: str, jenis: str) -> None:
    await init_models()
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    feats = data.get("features", []) if data.get("type") == "FeatureCollection" else [data]
    async with async_session_factory() as session:
        added = 0
        for f in feats:
            geom = f.get("geometry")
            if not geom:
                continue
            props = f.get("properties") or {}
            session.add(
                Zona(
                    nama=props.get("nama") or props.get("NAME") or f"InaRISK {jenis}",
                    jenis=jenis,
                    geometri=geom,
                    tingkat=props.get("tingkat") or props.get("CLASS"),
                )
            )
            added += 1
        await session.commit()
    print(f"Diimpor {added} zona {jenis} dari {path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", required=True)
    parser.add_argument("--jenis", default="tsunami", choices=["tsunami", "rawan_gempa", "pesisir"])
    args = parser.parse_args()
    asyncio.run(main_async(args.file, args.jenis))
