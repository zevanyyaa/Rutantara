"""Endpoint admin: laporan, audit, settings, sumber, apikey, simulasi, live."""

from __future__ import annotations

import secrets

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import db_session, require
from app.core.permissions import Aksi, Principal
from app.core.security import hash_api_key
from app.models.apikey import ApiKey
from app.models.pengaturan import Pengaturan
from app.repositories.bencana import BencanaRepository
from app.repositories.laporan import LaporanRepository
from app.repositories.sumber import SumberRepository
from app.schemas.admin import (
    ApiKeyIn,
    ApiKeyOut,
    AuditOut,
    BackfillIn,
    SettingItem,
    SimulasiIn,
)
from app.schemas.common import Halaman
from app.schemas.laporan import LaporanOut
from app.services.audit import AuditService
from app.services.live import LiveService
from app.utils.pagination import build, normalize

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/laporan", response_model=Halaman[LaporanOut])
async def list_laporan(
    status: str | None = None,
    page: int = 1,
    size: int = 20,
    principal: Principal = Depends(require(Aksi.LIHAT_LAPORAN)),
    session: AsyncSession = Depends(db_session),
):
    page, size, _ = normalize(page, size)
    rows, total = await LaporanRepository(session).query(status=status, page=page, size=size)
    return Halaman(items=[LaporanOut.model_validate(r) for r in rows], paginasi=build(total, page, size))


@router.patch("/laporan/{laporan_id}")
async def verifikasi_laporan(
    laporan_id: str,
    aksi: str = Query(..., pattern="^(terima|tolak)$"),
    request: Request = None,
    principal: Principal = Depends(require(Aksi.VERIFIKASI_LAPORAN)),
    session: AsyncSession = Depends(db_session),
):
    from app.services.report import ReportService

    lap = await ReportService(session).verifikasi(laporan_id, aksi, principal.user_id)
    await AuditService(session).log(
        aksi="admin_verifikasi_laporan", actor_id=principal.user_id, actor_role=principal.role,
        entitas="laporan", entitas_id=laporan_id,
        request_id=getattr(request.state, "request_id", None) if request else None,
    )
    return LaporanOut.model_validate(lap)


@router.get("/audit", response_model=Halaman[AuditOut])
async def list_audit(
    aksi: str | None = None,
    actor_id: str | None = None,
    page: int = 1,
    size: int = 50,
    principal: Principal = Depends(require(Aksi.LIHAT_AUDIT)),
    session: AsyncSession = Depends(db_session),
):
    page, size, _ = normalize(page, size)
    rows, total = await AuditService(session).query(
        aksi=aksi, actor_id=actor_id, page=page, size=size
    )
    return Halaman(items=[AuditOut.model_validate(r) for r in rows], paginasi=build(total, page, size))


@router.get("/settings", response_model=list[SettingItem])
async def get_settings_list(
    principal: Principal = Depends(require(Aksi.KELOLA_SETTINGS)),
    session: AsyncSession = Depends(db_session),
):
    rows = (await session.scalars(select(Pengaturan))).all()
    return [SettingItem(key=r.key, value=r.value, deskripsi=r.deskripsi) for r in rows]


@router.put("/settings", response_model=SettingItem)
async def put_setting(
    item: SettingItem,
    request: Request,
    principal: Principal = Depends(require(Aksi.KELOLA_SETTINGS)),
    session: AsyncSession = Depends(db_session),
):
    row = await session.scalar(select(Pengaturan).where(Pengaturan.key == item.key))
    if row is None:
        row = Pengaturan(key=item.key, value=item.value, deskripsi=item.deskripsi)
        session.add(row)
    else:
        row.value = item.value
    await session.flush()
    await AuditService(session).log(
        aksi="admin_put_setting", actor_id=principal.user_id, actor_role=principal.role,
        entitas="pengaturan", entitas_id=item.key,
        request_id=getattr(request.state, "request_id", None),
    )
    await session.commit()
    return SettingItem(key=row.key, value=row.value, deskripsi=row.deskripsi)


@router.post("/sumber/backfill")
async def trigger_backfill(
    body: BackfillIn,
    principal: Principal = Depends(require(Aksi.BACKFILL)),
    session: AsyncSession = Depends(db_session),
):
    from datetime import UTC, datetime

    from app.ingestion.backfill.runner import run_backfill

    start = datetime.fromisoformat(body.start).replace(tzinfo=UTC)
    end = datetime.fromisoformat(body.end).replace(tzinfo=UTC) if body.end else datetime.now(UTC)
    results = []
    for sumber in body.sumber:
        res = await run_backfill(session, sumber, start, end)
        results.append(res)
    return {"hasil": results}


@router.get("/sumber/error")
async def sumber_error(
    principal: Principal = Depends(require(Aksi.LIHAT_SUMBER)),
    session: AsyncSession = Depends(db_session),
):
    rows = await SumberRepository(session).all()
    return [
        {"nama": r.nama, "status": r.status, "pesan_error": r.pesan_error,
         "terakhir_error": r.terakhir_error.isoformat() if r.terakhir_error else None}
        for r in rows
    ]


@router.post("/simulasi")
async def simulasi(
    body: SimulasiIn,
    principal: Principal = Depends(require(Aksi.SIMULASI)),
    session: AsyncSession = Depends(db_session),
):
    from app.services.simulation import run_simulation

    return await run_simulation(session, body)


@router.get("/apikey", response_model=list[ApiKeyOut])
async def list_apikey(
    principal: Principal = Depends(require(Aksi.KELOLA_APIKEY)),
    session: AsyncSession = Depends(db_session),
):
    rows = (await session.scalars(select(ApiKey))).all()
    return [
        ApiKeyOut(
            id=r.id, nama=r.nama, prefix=r.prefix, scope=r.scope,
            is_aktif=r.is_aktif, created_at=r.created_at,
        )
        for r in rows
    ]


@router.post("/apikey", response_model=ApiKeyOut, status_code=201)
async def create_apikey(
    body: ApiKeyIn,
    principal: Principal = Depends(require(Aksi.KELOLA_APIKEY)),
    session: AsyncSession = Depends(db_session),
):
    raw = f"rtk_{secrets.token_urlsafe(32)}"
    prefix = raw[:10]
    row = ApiKey(
        nama=body.nama, prefix=prefix, key_hash=hash_api_key(raw),
        pemilik=body.pemilik, scope=body.scope or ["gempa:read"],
    )
    session.add(row)
    await session.flush()
    await session.commit()
    return ApiKeyOut(
        id=row.id, nama=row.nama, prefix=row.prefix, scope=row.scope,
        is_aktif=row.is_aktif, created_at=row.created_at, api_key=raw,
    )


@router.get("/live")
async def live_positions(
    request: Request,
    bencana_id: str | None = None,
    principal: Principal = Depends(require(Aksi.LIHAT_LOKASI)),
    session: AsyncSession = Depends(db_session),
):
    """Posisi live user - HANYA saat bencana aktif BESAR/DARURAT. Setiap akses diaudit."""
    bencana = await BencanaRepository(session).aktif_terbaru()
    if bencana is None or bencana.level not in ("besar", "darurat"):
        return {"aktif": False, "posisi": [], "agregat": [], "pesan": "Tidak ada bencana besar/darurat aktif."}
    audit = AuditService(session)
    await audit.log_location_access(
        actor_id=principal.user_id, actor_role=principal.role, target_user_id=None,
        alasan="pantau peta live", request_id=getattr(request.state, "request_id", None),
    )
    svc = LiveService(session)
    posisi = await svc.positions_for_staff(bencana.id)
    agregat = await svc.aggregated_density(bencana.id)
    return {"aktif": True, "posisi": posisi, "agregat": agregat}
