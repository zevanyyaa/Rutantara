"""Layanan simulasi latihan bencana."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.config.constants import LevelBencana, StatusBencana
from app.ingestion.normalize import NormalizedEvent
from app.repositories.gempa import GempaRepository

# Skenario radius
SKENARIO = {
    "gempa_m7": {"magnitudo": 7.0, "lat": -0.9, "lon": 119.85, "kedalaman_km": 10.0,
                 "lokasi": "Palu, Sulawesi Tengah", "wilayah": "Sulawesi"},
    "tsunami": {"magnitudo": 8.0, "lat": -0.9, "lon": 100.35, "kedalaman_km": 15.0,
                "lokasi": "Mentawai, Sumatra Barat", "wilayah": "Sumatra"},
    "gempa_kecil": {"magnitudo": 4.2, "lat": -6.2, "lon": 106.8, "kedalaman_km": 50.0,
                    "lokasi": "Jakarta", "wilayah": "Jawa"},
}


async def run_simulation(session: AsyncSession, body) -> dict:
    sk = SKENARIO.get(body.skenario, SKENARIO["gempa_m7"])
    mag = body.magnitudo if body.magnitudo is not None else sk["magnitudo"]
    lat = body.lat if body.lat is not None else sk["lat"]
    lon = body.lon if body.lon is not None else sk["lon"]
    depth = body.kedalaman_km if body.kedalaman_km is not None else sk["kedalaman_km"]
    potensi = "Berpotensi tsunami" if (body.potensi_tsunami or body.skenario == "tsunami") else None

    event = NormalizedEvent(
        sumber="SIMULASI",
        sumber_event_id=f"sim-{datetime.now(UTC).isoformat()}",
        waktu_utc=datetime.now(UTC),
        lat=lat, lon=lon, kedalaman_km=depth, magnitudo=mag, tipe_mag="Md",
        agensi="Simulasi", lokasi=sk["lokasi"], wilayah=sk["wilayah"],
        potensi_tsunami=potensi, dirasakan=None, is_realtime=True,
    )
    gempa = await GempaRepository(session).add(event)
    await session.commit()

    from app.services.bencana import BencanaService

    bencana = await BencanaService(session).evaluate_gempa(gempa)
    return {
        "pesan": "Simulasi dijalankan.",
        "gempa_id": gempa.id,
        "magnitudo": mag,
        "level": bencana.level if bencana else LevelBencana.BIASA.value,
        "bencana_id": bencana.id if bencana else None,
        "status_bencana": bencana.status if bencana else StatusBencana.SELESAI.value,
    }
