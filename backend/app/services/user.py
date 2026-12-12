"""Layanan pengguna: ringkasan status, klasifikasi pesisir, profil."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.disaster.tsunami_eta import eta_ke_titik
from app.domain.geo.coastline import approx_distance_coast_km, is_coastal
from app.models.user import User
from app.repositories.bencana import BencanaRepository
from app.repositories.user import UserRepository
from app.services.routing import RoutingService
from app.utils.geo_distance import format_jarak, haversine_km


class UserService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.users = UserRepository(session)
        self.bencana_repo = BencanaRepository(session)
        self.routing = RoutingService(session)

    async def update_pesisir_flag(self, user: User) -> bool:
        if user.lat is not None and user.lon is not None:
            user.is_pesisir = is_coastal(user.lon, user.lat)
            await self.session.commit()
        return user.is_pesisir

    async def status_ringkas(self, user: User) -> dict:
        bencana = await self.bencana_repo.aktif_terbaru()
        if bencana is None:
            return {
                "status": "Tidak ada catatan aktif",
                "status_bencana": {"level": "biasa", "pesan": "Tidak ada bencana aktif yang tercatat di Rutantara; bukan konfirmasi aman."},
                "rute": None,
                "pesisir": None,
            }
        jarak = None
        if user.lat is not None and bencana.lat is not None:
            jarak = round(haversine_km(bencana.lat, bencana.lon, user.lat, user.lon), 1)  # type: ignore[arg-type]

        level = bencana.level
        pesan = "Gempa tercatat (klasifikasi internal)" if level == "biasa" else f"{level.capitalize()}: gempa M{bencana.magnitudo or 0:.1f}"
        if jarak is not None:
            pesan += f", {format_jarak(jarak)} dari Anda"

        rute = None
        if level in ("besar", "darurat") and user.lat is not None and user.lon is not None:
            routes = await self.routing.rute_aman(
                user.lat, user.lon, mode="foot", tsunami_mode=bool(bencana.potensi_tsunami and is_coastal(user.lon, user.lat))
            )
            if routes:
                top = routes[0]
                rute = {
                    "tujuan": top.tujuan.nama,
                    "jarak_m": top.jarak_m,
                    "durasi_detik": top.durasi_detik,
                    "sumber": top.sumber,
                }

        return {
            "status": "Pemantauan" if level == "biasa" else "Waspada",
            "status_bencana": {
                "bencana_id": bencana.id,
                "level": level,
                "judul": bencana.judul,
                "magnitudo": bencana.magnitudo,
                "jarak_km": jarak,
                "pesan": pesan,
            },
            "rute": rute,
            "pesisir": None,
        }

    async def pesisir_status(self, user: User) -> dict:
        bencana = await self.bencana_repo.aktif_terbaru()
        is_pesisir = user.is_pesisir
        if user.lat is not None and user.lon is not None:
            is_pesisir = is_coastal(user.lon, user.lat)

        if not is_pesisir:
            return {
                "is_pesisir": False,
                "pesan": "Anda tidak terdeteksi berada di kawasan pesisir.",
            }

        if bencana is None:
            return {
                "is_pesisir": True,
                "pesan": "Belum ada catatan peringatan tsunami aktif di Rutantara. Rujuk BMKG.",
                "potensi_tsunami": False,
            }

        potensi = bencana.potensi_tsunami
        estimasi_label = bool((bencana.meta or {}).get("tsunami_estimasi"))
        eta_detik = None
        if potensi and user.lat is not None and user.lon is not None and bencana.lat is not None:
            eta_detik = eta_ke_titik(bencana.lat, bencana.lon, user.lat, user.lon)  # type: ignore[arg-type]

        jalur = None
        if potensi and user.lat is not None and user.lon is not None:
            routes = await self.routing.rute_aman(
                user.lat, user.lon, mode="foot", tsunami_mode=True
            )
            if routes:
                top = routes[0]
                jalur = {
                    "utama": {
                        "tujuan": {
                            "id": top.tujuan.id,
                            "nama": top.tujuan.nama,
                            "jenis": top.tujuan.jenis,
                            "lat": top.tujuan.lat,
                            "lon": top.tujuan.lon,
                            "elevasi_m": top.tujuan.elevasi_m,
                            "kapasitas": top.tujuan.kapasitas,
                            "alamat": top.tujuan.alamat,
                            "wilayah": top.tujuan.wilayah,
                        },
                        "jarak_m": top.jarak_m,
                        "durasi_detik": top.durasi_detik,
                        "geometri": top.geometri,
                        "mode": top.mode,
                        "sumber": top.sumber,
                        "skor": top.skor,
                        "risiko": top.risiko,
                        "petunjuk": top.petunjuk,
                    },
                    "alternatif": [],
                }

        jarak_pantai = None
        if user.lat is not None and user.lon is not None:
            jarak_pantai = approx_distance_coast_km(user.lon, user.lat)

        pesan = "Anda berada di kawasan pesisir."
        if potensi:
            pesan = (
                "PERINGATAN TSUNAMI: segera menuju tempat tinggi/jalur evakuasi. "
                "Ikuti arahan BMKG."
            )
        return {
            "is_pesisir": True,
            "potensi_tsunami": potensi,
            "estimasi_label": estimasi_label,
            "judul": bencana.judul if potensi else None,
            "eta_detik": eta_detik,
            "jarak_pantai_km": jarak_pantai,
            "jalur_evakuasi": jalur,
            "pesan": pesan,
        }
