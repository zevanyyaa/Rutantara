"""Layanan laporan warga & check-in keluarga."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.events import EV_LAPORAN_BARU, bus
from app.models.laporan import Laporan
from app.repositories.laporan import CheckInRepository, LaporanRepository


class ReportService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = LaporanRepository(session)
        self.checkins = CheckInRepository(session)

    async def buat_laporan(
        self,
        user_id: str | None,
        jenis: str,
        intensitas: str | None,
        lat: float | None,
        lon: float | None,
        wilayah: str | None,
        deskripsi: str | None,
        gempa_id: str | None = None,
    ) -> Laporan:
        from app.domain.crowd.felt_reports import normalize_intensity

        lap = await self.repo.create(
            user_id=user_id,
            gempa_id=gempa_id,
            jenis=jenis,
            intensitas=normalize_intensity(intensitas),
            lat=lat,
            lon=lon,
            wilayah=wilayah,
            deskripsi=deskripsi,
        )
        await self.session.commit()
        await bus.publish(
            EV_LAPORAN_BARU,
            {"laporan_id": lap.id, "jenis": jenis, "wilayah": wilayah},
        )
        return lap

    async def verifikasi(self, laporan_id: str, aksi: str, oleh: str) -> Laporan:
        from app.core.exceptions import NotFoundError
        from app.domain.crowd.verification import next_status

        lap = await self.repo.get(laporan_id)
        if lap is None:
            raise NotFoundError("Laporan tidak ditemukan")
        lap.status = next_status(aksi)
        lap.diverifikasi_oleh = oleh
        await self.session.commit()
        return lap

    async def checkin(
        self, user_id: str, status: str, pesan: str | None,
        lat: float | None, lon: float | None, bencana_id: str | None = None,
    ):
        c = await self.checkins.create(
            user_id=user_id, status=status, pesan=pesan,
            lat=lat, lon=lon, bencana_id=bencana_id,
        )
        await self.session.commit()
        return c
