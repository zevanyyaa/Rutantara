"""Repository status sumber data."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.constants import StatusSumber
from app.db.base import utcnow
from app.models.sumber import SumberStatus


class SumberRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_or_create(self, nama: str) -> SumberStatus:
        row = await self.session.scalar(select(SumberStatus).where(SumberStatus.nama == nama))
        if row is None:
            row = SumberStatus(nama=nama, status=StatusSumber.UNKNOWN.value)
            self.session.add(row)
            await self.session.flush()
        return row

    async def mark_success(
        self, nama: str, jumlah: int, latensi_ms: float | None = None
    ) -> None:
        row = await self.get_or_create(nama)
        row.status = StatusSumber.ONLINE.value
        row.terakhir_sukses = utcnow()
        row.jumlah_event_terakhir = jumlah
        row.latensi_ms = latensi_ms
        row.pesan_error = None
        await self.session.flush()

    async def mark_error(self, nama: str, pesan: str, degraded: bool = False) -> None:
        row = await self.get_or_create(nama)
        row.status = (
            StatusSumber.DEGRADED.value if degraded else StatusSumber.OFFLINE.value
        )
        row.terakhir_error = utcnow()
        row.pesan_error = pesan[:2000]
        await self.session.flush()

    async def all(self) -> list[SumberStatus]:
        rows = (await self.session.scalars(select(SumberStatus))).all()
        return list(rows)

    async def get(self, nama: str) -> SumberStatus | None:
        return await self.session.scalar(select(SumberStatus).where(SumberStatus.nama == nama))

    async def last_updated(self, nama: str) -> datetime | None:
        row = await self.get(nama)
        return row.terakhir_sukses if row else None
