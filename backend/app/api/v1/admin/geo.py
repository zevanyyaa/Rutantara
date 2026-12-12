"""Endpoint admin: titik aman & zona."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import db_session, require
from app.core.exceptions import NotFoundError
from app.core.permissions import Aksi, Principal
from app.models.geo import Zona
from app.domain.routing.discovery import discover_points
from app.repositories.geo import TitikAmanRepository, ZonaRepository
from app.schemas.admin import ZonaIn, ZonaOut
from app.schemas.routing import TitikAmanIn, TitikAmanOut
from app.services.audit import AuditService

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/titik-aman", response_model=list[TitikAmanOut])
async def list_titik_aman(
    principal: Principal = Depends(require(Aksi.KELOLA_TITIK_AMAN)),
    session: AsyncSession = Depends(db_session),
):
    rows = await TitikAmanRepository(session).all_aktif()
    return [
        TitikAmanOut(
            id=r.id, nama=r.nama, jenis=r.jenis, lat=r.lat, lon=r.lon,
            elevasi_m=r.elevasi_m, kapasitas=r.kapasitas, alamat=r.alamat, wilayah=r.wilayah, sumber=r.sumber,
        )
        for r in rows
    ]


@router.get("/titik-aman/discover")
async def discover_titik_aman(
    lat: float = Query(..., ge=-90, le=90),
    lon: float = Query(..., ge=-180, le=180),
    radius_m: int = Query(2000, ge=100, le=5000),
    principal: Principal = Depends(require(Aksi.KELOLA_TITIK_AMAN)),
):
    points = await discover_points(lat, lon, radius_m)
    return {"status": "ok" if points is not None else "tidak_tersedia", "kandidat": points or [],
            "pesan": "Data OSM untuk ditinjau admin; bukan daftar titik aman terverifikasi."}


@router.post("/titik-aman", response_model=TitikAmanOut, status_code=201)
async def create_titik_aman(
    body: TitikAmanIn,
    request: Request,
    principal: Principal = Depends(require(Aksi.KELOLA_TITIK_AMAN)),
    session: AsyncSession = Depends(db_session),
):
    row = await TitikAmanRepository(session).create(**body.model_dump(), sumber="manual")
    await AuditService(session).log(
        aksi="admin_create_titik_aman", actor_id=principal.user_id, actor_role=principal.role,
        entitas="titik_aman", entitas_id=str(row.id),
        request_id=getattr(request.state, "request_id", None),
    )
    await session.commit()
    return TitikAmanOut(
        id=row.id, nama=row.nama, jenis=row.jenis, lat=row.lat, lon=row.lon,
        elevasi_m=row.elevasi_m, kapasitas=row.kapasitas, alamat=row.alamat, wilayah=row.wilayah,
    )


@router.patch("/titik-aman/{titik_id}", response_model=TitikAmanOut)
async def patch_titik_aman(
    titik_id: int,
    body: TitikAmanIn,
    principal: Principal = Depends(require(Aksi.KELOLA_TITIK_AMAN)),
    session: AsyncSession = Depends(db_session),
):
    repo = TitikAmanRepository(session)
    row = await repo.get(titik_id)
    if row is None:
        raise NotFoundError("Titik aman tidak ditemukan")
    await repo.update(row, **body.model_dump())
    await session.commit()
    return TitikAmanOut(
        id=row.id, nama=row.nama, jenis=row.jenis, lat=row.lat, lon=row.lon,
        elevasi_m=row.elevasi_m, kapasitas=row.kapasitas, alamat=row.alamat, wilayah=row.wilayah,
    )


@router.delete("/titik-aman/{titik_id}")
async def delete_titik_aman(
    titik_id: int,
    principal: Principal = Depends(require(Aksi.KELOLA_TITIK_AMAN)),
    session: AsyncSession = Depends(db_session),
):
    repo = TitikAmanRepository(session)
    row = await repo.get(titik_id)
    if row is None:
        raise NotFoundError("Titik aman tidak ditemukan")
    await repo.delete(row)
    await session.commit()
    return {"pesan": "Titik aman dihapus"}


@router.get("/zona", response_model=list[ZonaOut])
async def list_zona(
    principal: Principal = Depends(require(Aksi.KELOLA_ZONA)),
    session: AsyncSession = Depends(db_session),
):
    rows = (await session.scalars(select(Zona))).all()
    return [ZonaOut.model_validate(r) for r in rows]


@router.post("/zona", response_model=ZonaOut, status_code=201)
async def create_zona(
    body: ZonaIn,
    request: Request,
    principal: Principal = Depends(require(Aksi.KELOLA_ZONA)),
    session: AsyncSession = Depends(db_session),
):
    row = await ZonaRepository(session).create(**body.model_dump())
    await AuditService(session).log(
        aksi="admin_create_zona", actor_id=principal.user_id, actor_role=principal.role,
        entitas="zona", entitas_id=str(row.id),
        request_id=getattr(request.state, "request_id", None),
    )
    await session.commit()
    return ZonaOut.model_validate(row)


@router.delete("/zona/{zona_id}")
async def delete_zona(
    zona_id: int,
    principal: Principal = Depends(require(Aksi.KELOLA_ZONA)),
    session: AsyncSession = Depends(db_session),
):
    repo = ZonaRepository(session)
    row = await repo.get(zona_id)
    if row is None:
        raise NotFoundError("Zona tidak ditemukan")
    await repo.delete(row)
    await session.commit()
    return {"pesan": "Zona dihapus"}
