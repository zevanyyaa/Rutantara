"""Layanan pengguna: ringkasan status, klasifikasi pesisir, profil."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.disaster.impact import bencana_terdekat, radius_terdampak
from app.domain.disaster.tsunami_eta import eta_ke_titik
from app.domain.geo.coastline import approx_distance_coast_km, is_coastal
from app.models.keluarga import AnggotaKeluarga, LokasiKeluarga
from app.models.user import User
from app.repositories.bencana import BencanaRepository
from app.repositories.keluarga import KeluargaRepository
from app.repositories.user import UserRepository
from app.services.routing import RoutingService
from app.utils.geo_distance import format_jarak, haversine_km

_LEVEL_SIAGA = ("besar", "darurat")


def _aware(dt: datetime | None) -> datetime | None:
    """SQLite mengembalikan datetime naive; samakan ke UTC agar bisa dibandingkan."""
    if dt is None:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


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
        bencana_list = await self.bencana_repo.aktif()
        bencana = bencana_terdekat(bencana_list, user.lat, user.lon)
        if bencana is None:
            return {
                "status": "Tidak ada catatan aktif",
                "status_bencana": {"level": "biasa", "pesan": "Tidak ada bencana aktif yang tercatat di Rutantara; bukan konfirmasi aman."},
                "alert_aktif": False,
                "alert_alasan": None,
                "keluarga_terdampak": [],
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

        # Any active alert-level event near the user counts, not only the newest one.
        dekat = self._bencana_dekat(user.lat, user.lon, bencana_list)
        wilayah_saya = dekat is not None
        keluarga = await self._keluarga_terdampak(user, bencana_list)
        alert_aktif = wilayah_saya or bool(keluarga)
        alasan: list[str] = []
        if wilayah_saya:
            alasan.append(f"Bencana aktif dalam radius {format_jarak(dekat)} dari lokasi Anda.")
        if keluarga:
            nama = ", ".join(keluarga[:5]) + (f" +{len(keluarga) - 5} lainnya" if len(keluarga) > 5 else "")
            alasan.append(f"Anggota keluarga di area terdampak: {nama}.")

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
            "alert_aktif": alert_aktif,
            "alert_alasan": " ".join(alasan) or None,
            "keluarga_terdampak": keluarga,
            "rute": rute,
            "pesisir": None,
        }

    async def _keluarga_terdampak(self, user: User, bencana_list: list) -> list[str]:
        """Nama anggota workspace keluarga yang lokasinya aktif di area bencana siaga."""
        if not bencana_list:
            return []
        workspaces = await KeluargaRepository(self.session).list_for_user(user.id)
        if not workspaces:
            return []
        # execute() (bukan scalars()) agar tiap baris berupa tuple
        # (LokasiKeluarga, AnggotaKeluarga) yang bisa di-unpack.
        rows = (
            await self.session.execute(
                select(LokasiKeluarga, AnggotaKeluarga)
                .join(
                    AnggotaKeluarga,
                    (AnggotaKeluarga.user_id == LokasiKeluarga.user_id)
                    & (AnggotaKeluarga.keluarga_id == LokasiKeluarga.keluarga_id),
                )
                .where(LokasiKeluarga.keluarga_id.in_([k.id for k in workspaces]))
            )
        ).all()
        now = datetime.now(UTC)
        terdampak: list[str] = []
        for lokasi, anggota in rows:
            if anggota.user_id == user.id:
                continue
            berakhir = _aware(lokasi.berakhir_pada)
            if berakhir is not None and berakhir <= now:
                continue
            if self._bencana_dekat(lokasi.lat, lokasi.lon, bencana_list) is not None and anggota.nama not in terdampak:
                terdampak.append(anggota.nama)
        return terdampak

    @staticmethod
    def _bencana_dekat(lat: float | None, lon: float | None, bencana_list: list) -> float | None:
        """Radius (km) of the first active alert-level event covering (lat, lon), else None."""
        if lat is None or lon is None:
            return None
        for b in bencana_list:
            if b.lat is None or b.lon is None or b.level not in _LEVEL_SIAGA:
                continue
            radius = b.radius_terdampak_km or radius_terdampak(b.magnitudo or 0.0)
            if haversine_km(b.lat, b.lon, lat, lon) <= radius:
                return radius
        return None

    async def pesisir_status(self, user: User) -> dict:
        bencana = await self.bencana_repo.aktif_dekat(user.lat, user.lon)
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
