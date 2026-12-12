"""Repository titik aman & zona."""

from __future__ import annotations

import math

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.geo import TitikAman, Zona


class TitikAmanRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def all_aktif(self) -> list[TitikAman]:
        return list(
            (
                await self.session.scalars(
                    select(TitikAman).where(TitikAman.is_aktif.is_(True))
                )
            ).all()
        )

    async def nearby_active(self, lat: float, lon: float, radius_km: float) -> list[TitikAman]:
        """Index-friendly bounding box; exact distance is checked by the service."""
        dlat = radius_km / 110.0
        dlon = radius_km / (110.0 * max(0.01, math.cos(math.radians(lat))))
        stmt = select(TitikAman).where(
            TitikAman.is_aktif.is_(True),
            TitikAman.lat.between(lat - dlat, lat + dlat),
            TitikAman.lon.between(lon - dlon, lon + dlon),
        )
        return list((await self.session.scalars(stmt)).all())

    async def get(self, titik_id: int) -> TitikAman | None:
        return await self.session.get(TitikAman, titik_id)

    async def create(self, **kwargs) -> TitikAman:
        t = TitikAman(**kwargs)
        self.session.add(t)
        await self.session.flush()
        return t

    async def update(self, titik: TitikAman, **fields) -> TitikAman:
        for k, v in fields.items():
            if v is not None and hasattr(titik, k):
                setattr(titik, k, v)
        await self.session.flush()
        return titik

    async def delete(self, titik: TitikAman) -> None:
        await self.session.delete(titik)
        await self.session.flush()


class ZonaRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def all_aktif(self, jenis: str | None = None) -> list[Zona]:
        stmt = select(Zona).where(Zona.is_aktif.is_(True))
        if jenis:
            stmt = stmt.where(Zona.jenis == jenis)
        return list((await self.session.scalars(stmt)).all())

    async def get(self, zona_id: int) -> Zona | None:
        return await self.session.get(Zona, zona_id)

    async def create(self, **kwargs) -> Zona:
        z = Zona(**kwargs)
        self.session.add(z)
        await self.session.flush()
        return z

    async def delete(self, zona: Zona) -> None:
        await self.session.delete(zona)
        await self.session.flush()
