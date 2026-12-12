"""Repository workspace keluarga, anggota, dan lokasi terjadwal."""

from __future__ import annotations

import secrets
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.keluarga import (
    LOKASI_SUMBER_TERJADWAL,
    AnggotaKeluarga,
    Keluarga,
    LokasiKeluarga,
)

_KODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def generate_kode_undangan(panjang: int = 8) -> str:
    """Kode undangan acak tanpa karakter ambigu (0/O, 1/I)."""
    return "".join(secrets.choice(_KODE_ALPHABET) for _ in range(panjang))


class KeluargaRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # ---------- Workspace ----------
    async def create(self, nama: str, owner_user_id: str, kode_undangan: str,
                     interval_jam: int = 3) -> Keluarga:
        keluarga = Keluarga(
            nama=nama,
            owner_user_id=owner_user_id,
            kode_undangan=kode_undangan,
            interval_jam=interval_jam,
            berbagi_otomatis=True,
        )
        self.session.add(keluarga)
        await self.session.flush()
        return keluarga

    async def get(self, keluarga_id: str) -> Keluarga | None:
        return await self.session.get(Keluarga, keluarga_id)

    async def get_by_kode(self, kode: str) -> Keluarga | None:
        return await self.session.scalar(
            select(Keluarga).where(Keluarga.kode_undangan == kode.upper())
        )

    async def list_for_user(self, user_id: str) -> list[Keluarga]:
        rows = await self.session.scalars(
            select(Keluarga)
            .join(AnggotaKeluarga, AnggotaKeluarga.keluarga_id == Keluarga.id)
            .where(AnggotaKeluarga.user_id == user_id)
            .order_by(Keluarga.created_at.asc())
        )
        return list(rows)

    # ---------- Anggota ----------
    async def membership(self, keluarga_id: str, user_id: str) -> AnggotaKeluarga | None:
        return await self.session.scalar(
            select(AnggotaKeluarga).where(
                AnggotaKeluarga.keluarga_id == keluarga_id,
                AnggotaKeluarga.user_id == user_id,
            )
        )

    async def list_anggota(self, keluarga_id: str) -> list[AnggotaKeluarga]:
        rows = await self.session.scalars(
            select(AnggotaKeluarga)
            .where(AnggotaKeluarga.keluarga_id == keluarga_id)
            .order_by(AnggotaKeluarga.created_at.asc())
        )
        return list(rows)

    async def get_anggota(self, anggota_id: int) -> AnggotaKeluarga | None:
        return await self.session.get(AnggotaKeluarga, anggota_id)

    async def add_anggota(
        self,
        keluarga_id: str,
        user_id: str | None,
        nama: str,
        telepon: str | None = None,
        peran: str = "anggota",
        status: str = "aktif",
        izin_lokasi_bencana: bool = False,
    ) -> AnggotaKeluarga:
        anggota = AnggotaKeluarga(
            keluarga_id=keluarga_id,
            user_id=user_id,
            nama=nama,
            telepon=telepon,
            peran=peran,
            status=status,
            izin_lokasi_bencana=izin_lokasi_bencana,
        )
        self.session.add(anggota)
        await self.session.flush()
        return anggota

    async def delete_anggota(self, anggota: AnggotaKeluarga) -> None:
        await self.session.delete(anggota)
        await self.session.flush()

    # ---------- Lokasi ----------
    async def lokasi_user(self, keluarga_id: str, user_id: str) -> LokasiKeluarga | None:
        return await self.session.scalar(
            select(LokasiKeluarga).where(
                LokasiKeluarga.keluarga_id == keluarga_id,
                LokasiKeluarga.user_id == user_id,
            )
        )

    async def lokasi_semua(self, keluarga_id: str) -> list[LokasiKeluarga]:
        rows = await self.session.scalars(
            select(LokasiKeluarga).where(LokasiKeluarga.keluarga_id == keluarga_id)
        )
        return list(rows)

    async def upsert_lokasi(
        self,
        keluarga_id: str,
        user_id: str,
        lat: float,
        lon: float,
        akurasi_m: float | None = None,
        sumber: str = LOKASI_SUMBER_TERJADWAL,
    ) -> LokasiKeluarga:
        now = datetime.now(UTC)
        row = await self.lokasi_user(keluarga_id, user_id)
        if row is None:
            row = LokasiKeluarga(
                keluarga_id=keluarga_id,
                user_id=user_id,
                lat=lat,
                lon=lon,
                akurasi_m=akurasi_m,
                sumber=sumber,
                dimulai_pada=now,
                diperbarui_pada=now,
                berakhir_pada=None,
            )
            self.session.add(row)
        else:
            row.lat = lat
            row.lon = lon
            row.akurasi_m = akurasi_m
            row.sumber = sumber
            row.diperbarui_pada = now
            row.berakhir_pada = None
        await self.session.flush()
        return row

    async def hentikan_lokasi(self, keluarga_id: str, user_id: str) -> bool:
        row = await self.lokasi_user(keluarga_id, user_id)
        if row is None:
            return False
        row.berakhir_pada = datetime.now(UTC)
        await self.session.flush()
        return True
