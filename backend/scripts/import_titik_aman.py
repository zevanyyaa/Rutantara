"""Import reviewed local evacuation points from GeoJSON; no auto-promotion of demo data."""
from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

from sqlalchemy import select

from app.config.constants import JenisTitikAman
from app.db.session import async_session_factory, init_models
from app.domain.geo.wilayah import classify
from app.domain.routing.locality import valid_coord
from app.models.geo import TitikAman


async def main_async(path: str, verified: bool = False) -> None:
    await init_models()
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    feats = data.get("features", []) if data.get("type") == "FeatureCollection" else [data]
    async with async_session_factory() as session:
        added = skipped = updated = 0
        for f in feats:
            geom = f.get("geometry") or {}
            props = f.get("properties") or {}
            if geom.get("type") != "Point":
                skipped += 1
                continue
            try:
                lon, lat = map(float, geom["coordinates"][:2])
            except (ValueError, KeyError, TypeError):
                skipped += 1
                continue
            nama = props.get("nama") or props.get("name")
            jenis = props.get("jenis")
            source = str(props.get("sumber") or "impor").strip().lower()[:32]
            if (not valid_coord(lon, lat) or not nama or jenis not in {j.value for j in JenisTitikAman}
                    or source in {"demo", "contoh", "sample"}):
                skipped += 1
                continue
            old = await session.scalar(select(TitikAman).where(TitikAman.nama == nama, TitikAman.lat == lat, TitikAman.lon == lon).limit(1))
            if old:
                if verified and (old.sumber or "").lower() not in {"demo", "contoh", "sample"} and not old.is_aktif:
                    old.is_aktif = True
                    old.meta = {**(old.meta or {}), "terverifikasi": True}
                    updated += 1
                else:
                    skipped += 1
                continue
            session.add(TitikAman(nama=nama, jenis=jenis, lat=lat, lon=lon,
                                 wilayah=props.get("wilayah") or classify(lon, lat), sumber=source,
                                 kapasitas=props.get("kapasitas"), elevasi_m=props.get("elevasi_m"),
                                 alamat=props.get("alamat"), is_aktif=verified,
                                 meta={"terverifikasi": verified}))
            await session.flush()
            added += 1
        await session.commit()
    print(f"Diimpor {added}; diaktifkan {updated}; dilewati {skipped}. Aktif/ditinjau: {verified}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", required=True)
    parser.add_argument("--verified", action="store_true", help="Konfirmasi seluruh titik telah ditinjau dengan sumber resmi/setempat.")
    args = parser.parse_args()
    asyncio.run(main_async(args.file, args.verified))
