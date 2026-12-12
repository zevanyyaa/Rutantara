"""Layanan bencana: evaluasi level, lifecycle, override."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.config.constants import LevelBencana, StatusBencana
from app.config.logging_conf import get_logger
from app.core.events import EV_BENCANA_LEVEL, EV_BENCANA_MULAI, EV_BENCANA_SELESAI, bus
from app.domain.disaster.classifier import ClassifyInput, classify_disaster
from app.domain.disaster.impact import radius_terdampak
from app.domain.disaster.lifecycle import next_state
from app.domain.disaster.rules.level_rules import LevelThresholds
from app.domain.disaster.tsunami import assess_tsunami
from app.models.bencana import Bencana
from app.models.gempa import Gempa
from app.repositories.bencana import BencanaRepository
from app.repositories.gempa import GempaRepository

log = get_logger(__name__)


class BencanaService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = BencanaRepository(session)
        self.gempa_repo = GempaRepository(session)

    async def evaluate_gempa(self, gempa: Gempa,
                             thresholds: LevelThresholds | None = None) -> Bencana | None:
        """Klasifikasikan gempa, kelola lifecycle bencana, catat history."""
        th = thresholds or LevelThresholds.from_settings()
        result = classify_disaster(
            ClassifyInput(
                magnitudo=gempa.magnitudo,
                kedalaman_km=gempa.kedalaman_km,
                lat=gempa.lat,
                lon=gempa.lon,
                potensi_tsunami=gempa.potensi_tsunami,
                dirasakan=gempa.dirasakan,
            ),
            thresholds=th,
        )
        tsunami = assess_tsunami(
            gempa.magnitudo, gempa.kedalaman_km, gempa.lat, gempa.lon,
            gempa.potensi_tsunami, thresholds=th,
        )

        gempa.sudah_evaluasi = True

        # Jika level biasa, tidak membuat bencana baru
        if result.level == LevelBencana.BIASA and await self.repo.aktif_terbaru() is None:
            await self.session.flush()
            return None

        bencana = await self.repo.aktif_terbaru()
        level_baru = result.level.value

        if bencana is None:
            if result.level == LevelBencana.BIASA:
                await self.session.flush()
                return None
            # Mulai bencana baru
            bencana = await self.repo.create(
                gempa_id=gempa.id,
                level=level_baru,
                status=StatusBencana.AKTIF.value,
                judul=_judul(gempa, result.level),
                deskripsi="; ".join(result.alasan),
                potensi_tsunami=tsunami.berpotensi,
                wilayah=gempa.wilayah,
                lat=gempa.lat,
                lon=gempa.lon,
                magnitudo=gempa.magnitudo,
                radius_terdampak_km=radius_terdampak(gempa.magnitudo),
                mulai_pada=datetime.now(UTC),
                meta={"tsunami_resmi": tsunami.resmi, "tsunami_estimasi": tsunami.estimasi},
            )
            await self.repo.add_history(
                bencana.id, level_baru, None, "; ".join(result.alasan), otomatis=True
            )
            await self.session.commit()
            await bus.publish(
                EV_BENCANA_MULAI,
                {
                    "bencana_id": bencana.id,
                    "level": level_baru,
                    "magnitudo": gempa.magnitudo,
                    "potensi_tsunami": tsunami.berpotensi,
                    "wilayah": gempa.wilayah,
                },
            )
            return bencana

        # Sudah ada bencana aktif -> tentukan aksi lifecycle
        action = next_state(bencana.level, level_baru, bencana_aktif=True)
        if action.aksi == "tetap":
            # Namun jika tsunami resmi baru muncul, naikkan
            if tsunami.berpotensi and not bencana.potensi_tsunami:
                action.aksi = "eskalasi"
                level_baru = LevelBencana.DARURAT.value
            else:
                await self.session.flush()
                return bencana

        level_lama = bencana.level
        bencana.level = level_baru
        bencana.potensi_tsunami = bencana.potensi_tsunami or tsunami.berpotensi
        if gempa.magnitudo >= (bencana.magnitudo or 0):
            bencana.gempa_id = gempa.id
            bencana.magnitudo = gempa.magnitudo
            bencana.lat = gempa.lat
            bencana.lon = gempa.lon
            bencana.wilayah = gempa.wilayah
            bencana.radius_terdampak_km = radius_terdampak(gempa.magnitudo)
        await self.repo.add_history(
            bencana.id, level_baru, level_lama, action.alasan, otomatis=True
        )
        await self.session.commit()
        await bus.publish(
            EV_BENCANA_LEVEL,
            {"bencana_id": bencana.id, "level": level_baru, "level_lama": level_lama},
        )
        return bencana

    async def override_level(
        self, bencana_id: str, level: str, oleh_user_id: str, alasan: str | None = None
    ) -> Bencana:
        bencana = await self.repo.get(bencana_id)
        if bencana is None:
            from app.core.exceptions import NotFoundError

            raise NotFoundError("Bencana tidak ditemukan")
        level_lama = bencana.level
        bencana.level = level
        await self.repo.add_history(
            bencana.id, level, level_lama, alasan, oleh_user_id=oleh_user_id, otomatis=False
        )
        await self.session.commit()
        await bus.publish(
            EV_BENCANA_LEVEL,
            {"bencana_id": bencana.id, "level": level, "level_lama": level_lama, "override": True},
        )
        return bencana

    async def akhiri(self, bencana_id: str, oleh_user_id: str, alasan: str | None = None) -> Bencana:
        bencana = await self.repo.get(bencana_id)
        if bencana is None:
            from app.core.exceptions import NotFoundError

            raise NotFoundError("Bencana tidak ditemukan")
        bencana.status = StatusBencana.SELESAI.value
        bencana.selesai_pada = datetime.now(UTC)
        bencana.diakhiri_oleh = oleh_user_id
        await self.session.commit()
        # Hapus live location untuk bencana ini (retensi saat selesai)
        from app.repositories.lokasi import LokasiRepository

        await LokasiRepository(self.session).purge_for_bencana(bencana_id)
        await self.session.commit()
        await bus.publish(EV_BENCANA_SELESAI, {"bencana_id": bencana_id})
        return bencana

    async def bencana_aktif(self) -> Bencana | None:
        return await self.repo.aktif_terbaru()


def _judul(gempa: Gempa, level: LevelBencana) -> str:
    lok = gempa.lokasi or gempa.wilayah or "Indonesia"
    return f"Gempa M{gempa.magnitudo:.1f} di {lok} ({level.label_id})"
