"""Endpoint laporan warga & check-in keluarga."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import db_session, get_current_user
from app.models.user import User
from app.repositories.bencana import BencanaRepository
from app.repositories.laporan import CheckInRepository
from app.schemas.laporan import CheckInIn, CheckInOut, LaporanOut, LaporIn
from app.services.report import ReportService

router = APIRouter(prefix="/user", tags=["user"])


@router.post("/lapor", response_model=LaporanOut, status_code=201)
async def lapor(
    body: LaporIn,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(db_session),
):
    lap = await ReportService(session).buat_laporan(
        user_id=user.id,
        jenis=body.jenis,
        intensitas=body.intensitas,
        lat=body.lat if body.lat is not None else user.lat,
        lon=body.lon if body.lon is not None else user.lon,
        wilayah=body.wilayah,
        deskripsi=body.deskripsi,
        gempa_id=body.gempa_id,
    )
    return LaporanOut.model_validate(lap)


@router.post("/checkin", response_model=CheckInOut, status_code=201)
async def checkin(
    body: CheckInIn,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(db_session),
):
    lat = body.lat if body.lat is not None else user.lat
    lon = body.lon if body.lon is not None else user.lon
    bencana = await BencanaRepository(session).aktif_dekat(lat, lon)
    c = await ReportService(session).checkin(
        user_id=user.id,
        status=body.status,
        pesan=body.pesan,
        lat=lat,
        lon=lon,
        bencana_id=bencana.id if bencana else None,
    )
    return CheckInOut.model_validate(c)


@router.get("/checkin", response_model=list[CheckInOut])
async def riwayat_checkin(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(db_session),
):
    rows = await CheckInRepository(session).riwayat_user(user.id)
    return [CheckInOut.model_validate(r) for r in rows]
