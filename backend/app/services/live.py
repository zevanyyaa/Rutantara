"""Layanan live location (konsen, TTL, audit)."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import PermissionErrorR
from app.domain.location.aggregation import aggregate_positions
from app.domain.location.sessions import boleh_live_location
from app.domain.location.ttl import ttl_expiry
from app.models.konsen import KONSEN_LOKASI, KONSEN_LOKASI_BENCANA
from app.repositories.bencana import BencanaRepository
from app.repositories.lokasi import LokasiRepository
from app.repositories.user import UserRepository


class LiveService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.lokasi = LokasiRepository(session)
        self.users = UserRepository(session)
        self.bencana = BencanaRepository(session)

    async def can_share(self, user_id: str) -> tuple[bool, str, str | None]:
        """Cek apakah user boleh membagikan lokasi sekarang."""
        konsen = await self.users.get_konsen(user_id)
        user = await self.users.get(user_id)
        bencana = await self.bencana.aktif_dekat(user.lat if user else None, user.lon if user else None)
        if bencana is None:
            return False, "Tidak ada bencana aktif", None
        dalam_area = True
        if user and user.lat is not None and bencana.lat is not None:
            from app.utils.geo_distance import haversine_km

            jarak = haversine_km(bencana.lat, bencana.lon, user.lat, user.lon)  # type: ignore[arg-type]
            dalam_area = jarak <= (bencana.radius_terdampak_km or 100) * 1.5
        check = boleh_live_location(
            bencana.level,
            True,
            konsen.get(KONSEN_LOKASI, False),
            konsen.get(KONSEN_LOKASI_BENCANA, False),
            dalam_area,
        )
        return check.diizinkan, check.alasan, bencana.id

    async def update_position(
        self, user_id: str, lat: float, lon: float, akurasi_m: float | None = None
    ) -> bool:
        allowed, alasan, bencana_id = await self.can_share(user_id)
        if not allowed:
            raise PermissionErrorR(f"Lokasi live ditolak: {alasan}")
        await self.lokasi.upsert(
            user_id, lat, lon, bencana_id, ttl_expiry(), akurasi_m=akurasi_m
        )
        await self.session.commit()
        return True

    async def positions_for_staff(self, bencana_id: str | None = None) -> list[dict]:
        rows = await self.lokasi.active_positions(bencana_id)
        return [
            {
                "user_id": r.user_id,
                "lat": r.lat,
                "lon": r.lon,
                "akurasi_m": r.akurasi_m,
                "diperbarui_pada": r.diperbarui_pada.isoformat(),
            }
            for r in rows
        ]

    async def aggregated_density(self, bencana_id: str | None = None) -> list[dict]:
        rows = await self.lokasi.active_positions(bencana_id)
        positions = [(r.lat, r.lon) for r in rows]
        return aggregate_positions(positions)

    async def purged_count_for_ended(self) -> int:
        return 0
