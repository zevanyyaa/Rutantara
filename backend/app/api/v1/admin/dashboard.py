"""Endpoint dashboard admin."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import db_session, require
from app.core.permissions import Aksi, Principal
from app.models.gempa import Gempa
from app.models.laporan import Laporan
from app.models.user import User
from app.repositories.bencana import BencanaRepository
from app.repositories.sumber import SumberRepository

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/dashboard")
async def dashboard(
    principal: Principal = Depends(require(Aksi.LIHAT_OVERVIEW)),
    session: AsyncSession = Depends(db_session),
):
    now = datetime.now(UTC)
    day_ago = now - timedelta(days=1)

    total_gempa = await session.scalar(select(func.count(Gempa.id))) or 0
    gempa_24h = await session.scalar(
        select(func.count(Gempa.id)).where(Gempa.waktu_utc >= day_ago)
    ) or 0
    total_user = await session.scalar(select(func.count(User.id))) or 0
    laporan_baru = await session.scalar(
        select(func.count(Laporan.id)).where(Laporan.status == "baru")
    ) or 0

    bencana_aktif = await BencanaRepository(session).aktif()
    sumber = await SumberRepository(session).all()

    return {
        "kpi": {
            "total_gempa": int(total_gempa),
            "gempa_24_jam": int(gempa_24h),
            "total_pengguna": int(total_user),
            "laporan_baru": int(laporan_baru),
        },
        "bencana_aktif": [
            {
                "id": b.id, "level": b.level, "judul": b.judul,
                "magnitudo": b.magnitudo, "wilayah": b.wilayah,
                "potensi_tsunami": b.potensi_tsunami,
                "mulai_pada": b.mulai_pada.isoformat(),
            }
            for b in bencana_aktif
        ],
        "sumber": [
            {"nama": s.nama, "status": s.status, "terakhir_sukses": s.terakhir_sukses.isoformat() if s.terakhir_sukses else None}
            for s in sumber
        ],
    }
