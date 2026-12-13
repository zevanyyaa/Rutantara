"""Repository bencana & level history."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.constants import StatusBencana
from app.models.bencana import Bencana, LevelHistory


class BencanaRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, bencana_id: str) -> Bencana | None:
        return await self.session.get(Bencana, bencana_id)

    async def aktif(self) -> list[Bencana]:
        rows = await self.session.scalars(
            select(Bencana)
            .where(Bencana.status == StatusBencana.AKTIF.value)
            .order_by(Bencana.mulai_pada.desc())
        )
        return list(rows)

    async def aktif_terbaru(self) -> Bencana | None:
        return await self.session.scalar(
            select(Bencana)
            .where(Bencana.status == StatusBencana.AKTIF.value)
            .order_by(Bencana.mulai_pada.desc())
            .limit(1)
        )

    async def aktif_dekat(self, lat: float | None, lon: float | None) -> Bencana | None:
        """Bencana aktif terdekat ke titik (terbaru bila titik tidak diketahui)."""
        from app.domain.disaster.impact import bencana_terdekat

        return bencana_terdekat(await self.aktif(), lat, lon)

    async def aktif_untuk_gempa(self, gempa_id: str) -> Bencana | None:
        return await self.session.scalar(
            select(Bencana).where(
                Bencana.gempa_id == gempa_id, Bencana.status == StatusBencana.AKTIF.value
            )
        )

    async def create(self, **kwargs) -> Bencana:
        bencana = Bencana(**kwargs)
        self.session.add(bencana)
        await self.session.flush()
        return bencana

    async def add_history(
        self,
        bencana_id: str,
        level_baru: str,
        level_lama: str | None,
        alasan: str | None = None,
        oleh_user_id: str | None = None,
        otomatis: bool = True,
    ) -> LevelHistory:
        h = LevelHistory(
            bencana_id=bencana_id,
            level_lama=level_lama,
            level_baru=level_baru,
            alasan=alasan,
            oleh_user_id=oleh_user_id,
            otomatis=otomatis,
        )
        self.session.add(h)
        await self.session.flush()
        return h

    async def history(self, bencana_id: str) -> list[LevelHistory]:
        rows = await self.session.scalars(
            select(LevelHistory)
            .where(LevelHistory.bencana_id == bencana_id)
            .order_by(LevelHistory.created_at.asc())
        )
        return list(rows)

    async def list_all(self, status: str | None = None, limit: int = 100) -> list[Bencana]:
        stmt = select(Bencana)
        if status:
            stmt = stmt.where(Bencana.status == status)
        stmt = stmt.order_by(Bencana.mulai_pada.desc()).limit(limit)
        return list((await self.session.scalars(stmt)).all())
