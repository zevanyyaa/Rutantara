"""Endpoint admin: bencana & alert."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import db_session, require
from app.core.exceptions import NotFoundError
from app.core.permissions import Aksi, Principal
from app.repositories.alert import AlertRepository
from app.repositories.bencana import BencanaRepository
from app.schemas.alert import (
    AlertIn,
    AlertOut,
    DeliveryOut,
    EstimasiPenerimaOut,
)
from app.schemas.bencana import BencanaOut, BencanaPatchIn, LevelHistoryOut
from app.services.alert import AlertService
from app.services.audit import AuditService
from app.services.bencana import BencanaService

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/bencana", response_model=list[BencanaOut])
async def list_bencana(
    status: str | None = None,
    principal: Principal = Depends(require(Aksi.KELOLA_BENCANA)),
    session: AsyncSession = Depends(db_session),
):
    rows = await BencanaRepository(session).list_all(status=status)
    return [BencanaOut.model_validate(r) for r in rows]


@router.get("/bencana/{bencana_id}/history", response_model=list[LevelHistoryOut])
async def history_bencana(
    bencana_id: str,
    principal: Principal = Depends(require(Aksi.KELOLA_BENCANA)),
    session: AsyncSession = Depends(db_session),
):
    rows = await BencanaRepository(session).history(bencana_id)
    return [LevelHistoryOut.model_validate(r) for r in rows]


@router.patch("/bencana/{bencana_id}", response_model=BencanaOut)
async def patch_bencana(
    bencana_id: str,
    body: BencanaPatchIn,
    request: Request,
    principal: Principal = Depends(require(Aksi.KELOLA_BENCANA)),
    session: AsyncSession = Depends(db_session),
):
    svc = BencanaService(session)
    if body.akhiri:
        bencana = await svc.akhiri(bencana_id, principal.user_id, body.alasan)
    elif body.level:
        bencana = await svc.override_level(
            bencana_id, body.level, principal.user_id, body.alasan
        )
    else:
        bencana = await BencanaRepository(session).get(bencana_id)
        if bencana is None:
            raise NotFoundError("Bencana tidak ditemukan")
        if body.radius_terdampak_km is not None:
            bencana.radius_terdampak_km = body.radius_terdampak_km
            await session.commit()
    await AuditService(session).log(
        aksi="admin_patch_bencana", actor_id=principal.user_id, actor_role=principal.role,
        entitas="bencana", entitas_id=bencana_id,
        request_id=getattr(request.state, "request_id", None),
        detail=body.model_dump(exclude_none=True),
    )
    return BencanaOut.model_validate(bencana)


@router.post("/alert", response_model=AlertOut, status_code=201)
async def create_alert(
    body: AlertIn,
    request: Request,
    principal: Principal = Depends(require(Aksi.KIRIM_ALERT)),
    session: AsyncSession = Depends(db_session),
):
    svc = AlertService(session)
    status = "terjadwal" if body.terjadwal_pada else "mengirim"
    alert = await svc.repo.create(
        bencana_id=body.bencana_id, dibuat_oleh=principal.user_id, level=body.level,
        judul=body.judul, isi=body.isi, kanal=body.kanal, target=body.target,
        status=status, terjadwal_pada=body.terjadwal_pada,
    )
    await session.commit()
    if not body.terjadwal_pada:
        await svc.kirim(alert)
    await AuditService(session).log(
        aksi="admin_kirim_alert", actor_id=principal.user_id, actor_role=principal.role,
        entitas="alert", entitas_id=alert.id,
        request_id=getattr(request.state, "request_id", None),
    )
    return AlertOut.model_validate(alert)


@router.get("/alert", response_model=list[AlertOut])
async def list_alert(
    status: str | None = None,
    principal: Principal = Depends(require(Aksi.KIRIM_ALERT)),
    session: AsyncSession = Depends(db_session),
):
    rows = await AlertRepository(session).list_alerts(status=status)
    return [AlertOut.model_validate(r) for r in rows]


@router.get("/alert/estimasi-penerima", response_model=EstimasiPenerimaOut)
async def estimasi_penerima(
    bencana_id: str | None = None,
    principal: Principal = Depends(require(Aksi.KIRIM_ALERT)),
    session: AsyncSession = Depends(db_session),
):
    return await AlertService(session).estimasi_penerima(bencana_id, None)


@router.get("/alert/{alert_id}/delivery", response_model=list[DeliveryOut])
async def alert_delivery(
    alert_id: str,
    principal: Principal = Depends(require(Aksi.KIRIM_ALERT)),
    session: AsyncSession = Depends(db_session),
):
    rows = await AlertRepository(session).deliveries(alert_id)
    return [DeliveryOut.model_validate(r) for r in rows]


@router.post("/alert/{alert_id}/tarik", response_model=AlertOut)
async def tarik_alert(
    alert_id: str,
    request: Request,
    principal: Principal = Depends(require(Aksi.KIRIM_ALERT)),
    session: AsyncSession = Depends(db_session),
):
    alert = await AlertService(session).tarik(alert_id, principal.user_id)
    await AuditService(session).log(
        aksi="admin_tarik_alert", actor_id=principal.user_id, actor_role=principal.role,
        entitas="alert", entitas_id=alert_id,
        request_id=getattr(request.state, "request_id", None),
    )
    return AlertOut.model_validate(alert)
