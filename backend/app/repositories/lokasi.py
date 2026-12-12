"""Repository live location."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.lokasi import LiveLokasi


class LokasiRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def upsert(
        self,
        user_id: str,
        lat: float,
        lon: float,
        bencana_id: str | None,
        expires_at: datetime,
        akurasi_m: float | None = None,
    ) -> LiveLokasi:
        row = await self.session.scalar(
            select(LiveLokasi).where(LiveLokasi.user_id == user_id)
        )
        if row is None:
            row = LiveLokasi(
                user_id=user_id, lat=lat, lon=lon, bencana_id=bencana_id,
                akurasi_m=akurasi_m, expires_at=expires_at,
            )
            self.session.add(row)
        else:
            row.lat = lat
            row.lon = lon
            row.bencana_id = bencana_id
            row.akurasi_m = akurasi_m
            row.diperbarui_pada = datetime.now(UTC)
            row.expires_at = expires_at
        await self.session.flush()
        return row

    async def active_positions(self, bencana_id: str | None = None) -> list[LiveLokasi]:
        now = datetime.now(UTC)
        stmt = select(LiveLokasi).where(LiveLokasi.expires_at > now)
        if bencana_id:
            stmt = stmt.where(LiveLokasi.bencana_id == bencana_id)
        return list((await self.session.scalars(stmt)).all())

    async def get_user(self, user_id: str) -> LiveLokasi | None:
        return await self.session.scalar(
            select(LiveLokasi).where(LiveLokasi.user_id == user_id)
        )

    async def purge_for_bencana(self, bencana_id: str) -> int:
        result = await self.session.execute(
            delete(LiveLokasi).where(LiveLokasi.bencana_id == bencana_id)
        )
        return result.rowcount or 0

    async def purge_expired(self) -> int:
        now = datetime.now(UTC)
        result = await self.session.execute(
            delete(LiveLokasi).where(LiveLokasi.expires_at <= now)
        )
        return result.rowcount or 0

    async def purge_all(self) -> int:
        result = await self.session.execute(delete(LiveLokasi))
        return result.rowcount or 0
