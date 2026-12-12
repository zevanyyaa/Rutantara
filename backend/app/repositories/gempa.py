"""Repository gempa."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ingestion.normalize import NormalizedEvent
from app.models.gempa import Gempa
from app.models.sumber import GempaSumber


class GempaRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, event: NormalizedEvent) -> Gempa:
        gempa = Gempa(
            sumber=event.sumber,
            sumber_event_id=event.sumber_event_id,
            waktu_utc=event.waktu_utc,
            lat=event.lat,
            lon=event.lon,
            kedalaman_km=event.kedalaman_km,
            magnitudo=event.magnitudo,
            tipe_mag=event.tipe_mag,
            agensi=event.agensi,
            lokasi=event.lokasi,
            wilayah=event.wilayah,
            potensi_tsunami=event.potensi_tsunami,
            dirasakan=event.dirasakan,
            is_realtime=event.is_realtime,
            geom_lat=event.lat,
            geom_lon=event.lon,
            diperbarui_pada=datetime.now(UTC),
            meta=event.meta or None,
        )
        self.session.add(gempa)
        await self.session.flush()
        # jejak sumber primer
        self.session.add(
            GempaSumber(
                gempa_id=gempa.id,
                sumber=event.sumber,
                sumber_event_id=event.sumber_event_id,
                sumber_magnitudo=event.magnitudo,
                sumber_waktu_utc=event.waktu_utc,
                is_primary=True,
            )
        )
        for s in (event.meta or {}).get("sumber_terkait", []):
            self.session.add(
                GempaSumber(gempa_id=gempa.id, sumber=s, is_primary=False)
            )
        await self.session.flush()
        return gempa

    async def update_from_event(self, gempa: Gempa, event: NormalizedEvent) -> Gempa:
        """Perbarui event kanonik (mis. eskalasi magnitudo / data BMKG masuk)."""
        gempa.sumber = event.sumber
        gempa.sumber_event_id = event.sumber_event_id
        gempa.waktu_utc = event.waktu_utc
        gempa.lat = event.lat
        gempa.lon = event.lon
        gempa.kedalaman_km = event.kedalaman_km
        gempa.magnitudo = event.magnitudo
        gempa.tipe_mag = event.tipe_mag
        gempa.agensi = event.agensi
        gempa.lokasi = event.lokasi
        gempa.wilayah = event.wilayah
        gempa.potensi_tsunami = event.potensi_tsunami or gempa.potensi_tsunami
        gempa.dirasakan = event.dirasakan or gempa.dirasakan
        gempa.is_realtime = event.is_realtime
        gempa.diperbarui_pada = datetime.now(UTC)
        gempa.sudah_evaluasi = False
        gempa.geom_lat = event.lat
        gempa.geom_lon = event.lon
        await self.session.flush()
        # tambah relasi sumber baru bila ada
        await self._add_source_trace(gempa.id, event)
        return gempa

    async def _add_source_trace(self, gempa_id: str, event: NormalizedEvent) -> None:
        for s in (event.meta or {}).get("sumber_terkait", []):
            existing = await self.session.scalar(
                select(GempaSumber).where(
                    GempaSumber.gempa_id == gempa_id, GempaSumber.sumber == s
                )
            )
            if not existing:
                self.session.add(GempaSumber(gempa_id=gempa_id, sumber=s))

    async def find_duplicate(
        self,
        event: NormalizedEvent,
        time_tol: int = 15,
        coord_tol: float = 0.5,
    ) -> Gempa | None:
        """Cari event kanonik yang sama dalam toleransi."""
        start = event.waktu_utc - timedelta(seconds=time_tol)
        end = event.waktu_utc + timedelta(seconds=time_tol)
        stmt = select(Gempa).where(
            Gempa.waktu_utc >= start,
            Gempa.waktu_utc <= end,
            Gempa.lat >= event.lat - coord_tol,
            Gempa.lat <= event.lat + coord_tol,
            Gempa.lon >= event.lon - coord_tol,
            Gempa.lon <= event.lon + coord_tol,
        )
        return await self.session.scalar(stmt)

    async def find_by_source_event(self, sumber: str, sumber_event_id: str) -> Gempa | None:
        stmt = select(Gempa).where(
            Gempa.sumber == sumber, Gempa.sumber_event_id == sumber_event_id
        )
        return await self.session.scalar(stmt)

    # ---------- Query publik ----------
    def _apply_filters(
        self,
        stmt: Select,
        start: datetime | None,
        end: datetime | None,
        min_mag: float | None,
        max_mag: float | None,
        min_depth: float | None,
        max_depth: float | None,
        bbox: tuple[float, float, float, float] | None,
        sumber: str | None,
        wilayah: str | None,
    ) -> Select:
        if start:
            stmt = stmt.where(Gempa.waktu_utc >= start)
        if end:
            stmt = stmt.where(Gempa.waktu_utc <= end)
        if min_mag is not None:
            stmt = stmt.where(Gempa.magnitudo >= min_mag)
        if max_mag is not None:
            stmt = stmt.where(Gempa.magnitudo <= max_mag)
        if min_depth is not None:
            stmt = stmt.where(Gempa.kedalaman_km >= min_depth)
        if max_depth is not None:
            stmt = stmt.where(Gempa.kedalaman_km <= max_depth)
        if bbox:
            stmt = stmt.where(
                Gempa.lon >= bbox[0],
                Gempa.lat >= bbox[1],
                Gempa.lon <= bbox[2],
                Gempa.lat <= bbox[3],
            )
        if sumber:
            stmt = stmt.where(Gempa.sumber == sumber)
        if wilayah:
            stmt = stmt.where(Gempa.wilayah == wilayah)
        return stmt

    async def query(
        self,
        start: datetime | None = None,
        end: datetime | None = None,
        min_mag: float | None = None,
        max_mag: float | None = None,
        min_depth: float | None = None,
        max_depth: float | None = None,
        bbox: tuple[float, float, float, float] | None = None,
        sumber: str | None = None,
        wilayah: str | None = None,
        page: int = 1,
        size: int = 20,
        sort: str = "-waktu_utc",
    ) -> tuple[list[Gempa], int]:
        base = select(Gempa)
        base = self._apply_filters(
            base, start, end, min_mag, max_mag, min_depth, max_depth, bbox, sumber, wilayah
        )
        count_stmt = select(func.count()).select_from(base.subquery())
        total = await self.session.scalar(count_stmt) or 0

        order_col = self._order_column(sort)
        stmt = base.order_by(order_col).offset((page - 1) * size).limit(size)
        rows = (await self.session.scalars(stmt)).all()
        return list(rows), int(total)

    def _order_column(self, sort: str):
        desc = sort.startswith("-")
        field = sort.lstrip("-")
        mapping = {
            "waktu_utc": Gempa.waktu_utc,
            "magnitudo": Gempa.magnitudo,
            "kedalaman_km": Gempa.kedalaman_km,
        }
        col = mapping.get(field, Gempa.waktu_utc)
        return col.desc() if desc else col.asc()

    async def terbaru(self, limit: int = 20, realtime_only: bool = False) -> list[Gempa]:
        stmt = select(Gempa)
        if realtime_only:
            stmt = stmt.where(Gempa.is_realtime.is_(True))
        stmt = stmt.order_by(Gempa.waktu_utc.desc()).limit(limit)
        return list((await self.session.scalars(stmt)).all())

    async def get(self, gempa_id: str) -> Gempa | None:
        return await self.session.get(Gempa, gempa_id)

    async def stream(
        self,
        start: datetime | None = None,
        end: datetime | None = None,
        min_mag: float | None = None,
        max_mag: float | None = None,
        min_depth: float | None = None,
        max_depth: float | None = None,
        bbox: tuple[float, float, float, float] | None = None,
        sumber: str | None = None,
        wilayah: str | None = None,
        limit: int = 50000,
    ):
        base = select(Gempa)
        base = self._apply_filters(
            base, start, end, min_mag, max_mag, min_depth, max_depth, bbox, sumber, wilayah
        )
        stmt = base.order_by(Gempa.waktu_utc.desc()).limit(limit).execution_options(
            stream_results=True, yield_per=500
        )
        result = await self.session.stream_scalars(stmt)
        async for row in result:
            yield row

    async def stats(
        self,
        start: datetime | None,
        end: datetime | None,
        group: str = "hari",
    ) -> list[dict]:
        """Statistik agregat per hari/bulan/tahun."""
        # Untuk portabilitas SQLite/Postgres, hitung di Python sederhana.
        stmt = select(Gempa.waktu_utc, Gempa.magnitudo)
        if start:
            stmt = stmt.where(Gempa.waktu_utc >= start)
        if end:
            stmt = stmt.where(Gempa.waktu_utc <= end)
        rows = (await self.session.execute(stmt)).all()
        buckets: dict[str, list[float]] = {}
        for waktu, mag in rows:
            if isinstance(waktu, str):
                waktu = datetime.fromisoformat(waktu)
            key = self._bucket_key(waktu, group)
            buckets.setdefault(key, []).append(mag)
        out = []
        for key in sorted(buckets):
            mags = buckets[key]
            out.append(
                {
                    "periode": key,
                    "jumlah": len(mags),
                    "rata_magnitudo": round(sum(mags) / len(mags), 2),
                    "maks_magnitudo": round(max(mags), 2),
                }
            )
        return out

    @staticmethod
    def _bucket_key(dt: datetime | None, group: str) -> str:
        if dt is None:
            return "unknown"
        if group == "tahun":
            return f"{dt.year}"
        if group == "bulan":
            return f"{dt.year}-{dt.month:02d}"
        return f"{dt.year}-{dt.month:02d}-{dt.day:02d}"

    async def count(self) -> int:
        return int(await self.session.scalar(select(func.count(Gempa.id))) or 0)

    async def sumber_terkait(self, gempa_id: str) -> list[str]:
        stmt = select(GempaSumber.sumber).where(GempaSumber.gempa_id == gempa_id)
        return list((await self.session.scalars(stmt)).all())

    async def unprocessed(self, limit: int = 50) -> list[Gempa]:
        stmt = (
            select(Gempa)
            .where(Gempa.sudah_evaluasi.is_(False))
            .order_by(Gempa.waktu_utc.desc())
            .limit(limit)
        )
        return list((await self.session.scalars(stmt)).all())
