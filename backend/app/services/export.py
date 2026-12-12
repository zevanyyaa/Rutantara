"""Layanan ekspor CSV gempa (streaming)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.gempa import GempaRepository
from app.utils.csv_stream import stream_csv


class ExportService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = GempaRepository(session)

    async def stream_gempa_csv(
        self,
        start: datetime | None = None,
        end: datetime | None = None,
        min_mag: float | None = None,
        max_mag: float | None = None,
        sumber: str | None = None,
        wilayah: str | None = None,
    ) -> AsyncIterator[str]:
        gempa_iter = self.repo.stream(
            start=start, end=end, min_mag=min_mag, max_mag=max_mag,
            sumber=sumber, wilayah=wilayah,
        )
        async for chunk in stream_csv(gempa_iter):
            yield chunk
