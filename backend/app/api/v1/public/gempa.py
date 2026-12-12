"""Endpoint publik gempa (real-time & arsip)."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import db_session
from app.repositories.gempa import GempaRepository
from app.schemas.common import BboxParam, Halaman
from app.schemas.gempa import GempaDetail, GempaOut, GempaStatsOut
from app.services.export import ExportService
from app.utils.pagination import build, normalize

router = APIRouter(prefix="/gempa", tags=["gempa"])


def _parse_dt(raw: str | None) -> datetime | None:
    if not raw:
        return None
    from app.utils.timeutil import ensure_utc

    return ensure_utc(datetime.fromisoformat(raw.replace("Z", "+00:00")))


@router.get("/terbaru", response_model=list[GempaOut])
async def gempa_terbaru(
    limit: int = Query(20, ge=1, le=100),
    realtime: bool = Query(False),
    session: AsyncSession = Depends(db_session),
):
    repo = GempaRepository(session)
    rows = await repo.terbaru(limit=limit, realtime_only=realtime)
    return rows


@router.get("", response_model=Halaman[GempaOut])
async def list_gempa(
    start: str | None = None,
    end: str | None = None,
    minMag: float | None = None,  # noqa: N803
    maxMag: float | None = None,  # noqa: N803
    minDepth: float | None = None,  # noqa: N803
    maxDepth: float | None = None,  # noqa: N803
    bbox: str | None = None,
    sumber: str | None = None,
    wilayah: str | None = None,
    page: int = 1,
    size: int = 20,
    sort: str = "-waktu_utc",
    session: AsyncSession = Depends(db_session),
):
    page, size, _ = normalize(page, size)
    bb = BboxParam.parse(bbox)
    bbox_tuple = (bb.min_lon, bb.min_lat, bb.max_lon, bb.max_lat) if bb else None
    repo = GempaRepository(session)
    rows, total = await repo.query(
        start=_parse_dt(start),
        end=_parse_dt(end),
        min_mag=minMag,
        max_mag=maxMag,
        min_depth=minDepth,
        max_depth=maxDepth,
        bbox=bbox_tuple,
        sumber=sumber,
        wilayah=wilayah,
        page=page,
        size=size,
        sort=sort,
    )
    return Halaman(items=[GempaOut.model_validate(r) for r in rows], paginasi=build(total, page, size))


@router.get("/stats", response_model=GempaStatsOut)
async def gempa_stats(
    start: str | None = None,
    end: str | None = None,
    group: str = Query("hari", pattern="^(hari|bulan|tahun)$"),
    session: AsyncSession = Depends(db_session),
):
    repo = GempaRepository(session)
    items = await repo.stats(_parse_dt(start), _parse_dt(end), group)
    return GempaStatsOut(group=group, items=items)


@router.get("/export.csv")
async def gempa_export_csv(
    start: str | None = None,
    end: str | None = None,
    minMag: float | None = None,  # noqa: N803
    maxMag: float | None = None,  # noqa: N803
    sumber: str | None = None,
    wilayah: str | None = None,
    session: AsyncSession = Depends(db_session),
):
    svc = ExportService(session)

    async def gen():
        async for chunk in svc.stream_gempa_csv(
            start=_parse_dt(start), end=_parse_dt(end), min_mag=minMag,
            max_mag=maxMag, sumber=sumber, wilayah=wilayah,
        ):
            yield chunk

    headers = {"Content-Disposition": "attachment; filename=gempa_rutantara.csv"}
    return StreamingResponse(gen(), media_type="text/csv; charset=utf-8", headers=headers)


@router.get("/{gempa_id}", response_model=GempaDetail)
async def detail_gempa(gempa_id: str, session: AsyncSession = Depends(db_session)):
    from app.core.exceptions import NotFoundError

    repo = GempaRepository(session)
    row = await repo.get(gempa_id)
    if row is None:
        raise NotFoundError("Gempa tidak ditemukan")
    sumber = await repo.sumber_terkait(gempa_id)
    detail = GempaDetail.model_validate(row)
    detail.sumber_terkait = sumber
    return detail
