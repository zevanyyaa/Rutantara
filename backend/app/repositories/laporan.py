"""Repository laporan warga & check-in keluarga."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.laporan import CheckInKeluarga, Laporan


class LaporanRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, **kwargs) -> Laporan:
        lap = Laporan(**kwargs)
        self.session.add(lap)
        await self.session.flush()
        return lap

    async def get(self, laporan_id: str) -> Laporan | None:
        return await self.session.get(Laporan, laporan_id)

    async def query(
        self, status: str | None = None, page: int = 1, size: int = 20
    ) -> tuple[list[Laporan], int]:
        stmt = select(Laporan)
        if status:
            stmt = stmt.where(Laporan.status == status)
        total = await self.session.scalar(
            select(func.count()).select_from(stmt.subquery())
        ) or 0
        stmt = stmt.order_by(Laporan.waktu_lapor.desc()).offset((page - 1) * size).limit(size)
        return list((await self.session.scalars(stmt)).all()), int(total)

    async def for_gempa(self, gempa_id: str) -> list[Laporan]:
        return list(
            (
                await self.session.scalars(
                    select(Laporan).where(Laporan.gempa_id == gempa_id)
                )
            ).all()
        )

    async def count_by_status(self) -> dict[str, int]:
        rows = (
            await self.session.execute(
                select(Laporan.status, func.count()).group_by(Laporan.status)
            )
        ).all()
        return {s: c for s, c in rows}

    async def riwayat_user(self, user_id: str, limit: int = 50) -> list[Laporan]:
        return list(
            (
                await self.session.scalars(
                    select(Laporan)
                    .where(Laporan.user_id == user_id)
                    .order_by(Laporan.waktu_lapor.desc())
                    .limit(limit)
                )
            ).all()
        )


class CheckInRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, **kwargs) -> CheckInKeluarga:
        c = CheckInKeluarga(**kwargs)
        self.session.add(c)
        await self.session.flush()
        return c

    async def riwayat_user(self, user_id: str, limit: int = 20) -> list[CheckInKeluarga]:
        return list(
            (
                await self.session.scalars(
                    select(CheckInKeluarga)
                    .where(CheckInKeluarga.user_id == user_id)
                    .order_by(CheckInKeluarga.created_at.desc())
                    .limit(limit)
                )
            ).all()
        )

    async def latest(self, user_id: str) -> CheckInKeluarga | None:
        return await self.session.scalar(
            select(CheckInKeluarga)
            .where(CheckInKeluarga.user_id == user_id)
            .order_by(CheckInKeluarga.created_at.desc())
            .limit(1)
        )
