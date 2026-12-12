"""Endpoint publik status sumber & batas wilayah."""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import db_session
from app.config.settings import get_settings
from app.repositories.sumber import SumberRepository
from app.schemas.geo import SumberStatusOut

router = APIRouter(tags=["sumber"])

SUMBER_DEFAULT = ["ISC", "USGS", "EMSC", "BMKG"]


@router.get("/sumber/status", response_model=list[SumberStatusOut])
async def status_sumber(session: AsyncSession = Depends(db_session)):
    repo = SumberRepository(session)
    rows = {r.nama: r for r in await repo.all()}
    out = []
    for nama in SUMBER_DEFAULT:
        if nama in rows:
            out.append(SumberStatusOut.model_validate(rows[nama]))
        else:
            out.append(
                SumberStatusOut(
                    nama=nama, status="unknown", aktif=True,
                    jumlah_event_terakhir=0,
                )
            )
    return out


@router.get("/batas")
async def batas_indonesia():
    """GeoJSON batas Indonesia (disederhanakan untuk peta frontend)."""
    path = get_settings().geo_dir / "indonesia_simplified.geojson"
    if not path.exists():
        return JSONResponse({"type": "FeatureCollection", "features": []})
    with path.open(encoding="utf-8") as f:
        data = json.load(f)
    return JSONResponse(data)
