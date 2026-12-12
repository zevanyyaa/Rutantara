"""Layanan family control: workspace keluarga + berbagi lokasi berkala.

Anggota dalam satu workspace dapat saling melihat posisi terakhir dan apakah
daerah tempat anggota berada sedang terdampak bencana aktif.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.constants import LevelBencana
from app.core.exceptions import ConflictError, NotFoundError, PermissionErrorR
from app.domain.disaster.impact import radius_terdampak
from app.models.bencana import Bencana
from app.models.keluarga import (
    LOKASI_SUMBER_BENCANA,
    LOKASI_SUMBER_MANUAL,
    LOKASI_SUMBER_TERJADWAL,
    AnggotaKeluarga,
    Keluarga,
    LokasiKeluarga,
)
from app.models.konsen import KONSEN_LOKASI_KELUARGA
from app.models.user import User
from app.repositories.bencana import BencanaRepository
from app.repositories.keluarga import KeluargaRepository, generate_kode_undangan
from app.repositories.user import UserRepository
from app.schemas.keluarga import (
    AnggotaKeluargaOut,
    BencanaRingkasOut,
    KeluargaDetailOut,
    KeluargaOut,
    LokasiKeluargaOut,
)
from app.utils.geo_distance import haversine_km

_SUMBER_VALID = {LOKASI_SUMBER_TERJADWAL, LOKASI_SUMBER_MANUAL, LOKASI_SUMBER_BENCANA}


def _urut_level(level: str | None) -> int:
    try:
        return LevelBencana(level or "biasa").urutan
    except ValueError:
        return -1


def _aware(dt: datetime | None) -> datetime | None:
    """SQLite mengembalikan datetime naive; samakan ke UTC agar bisa dibandingkan."""
    if dt is None:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


class KeluargaService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = KeluargaRepository(session)
        self.bencana_repo = BencanaRepository(session)
        self.users = UserRepository(session)

    # ------------------------------------------------------------------
    # Workspace
    # ------------------------------------------------------------------
    async def buat(self, user: User, nama: str, interval_jam: int = 3) -> KeluargaDetailOut:
        kode = await self._kode_unik()
        keluarga = await self.repo.create(
            nama=nama.strip(), owner_user_id=user.id, kode_undangan=kode,
            interval_jam=interval_jam,
        )
        await self.repo.add_anggota(
            keluarga.id, user.id, user.nama or "Saya", user.telepon,
            peran="owner", status="aktif",
        )
        await self.session.commit()
        return await self.detail(user, keluarga.id)

    async def gabung(self, user: User, kode: str) -> KeluargaDetailOut:
        keluarga = await self.repo.get_by_kode(kode.strip().upper())
        if keluarga is None:
            raise NotFoundError("Kode undangan tidak ditemukan")
        if await self.repo.membership(keluarga.id, user.id) is not None:
            return await self.detail(user, keluarga.id)
        await self.repo.add_anggota(
            keluarga.id, user.id, user.nama or "Anggota", user.telepon,
            peran="anggota", status="aktif",
        )
        await self.session.commit()
        return await self.detail(user, keluarga.id)

    async def daftar(self, user: User) -> list[KeluargaOut]:
        rows = await self.repo.list_for_user(user.id)
        out: list[KeluargaOut] = []
        for k in rows:
            anggota = await self.repo.membership(k.id, user.id)
            out.append(self._keluarga_out(k, anggota.peran if anggota else "anggota"))
        return out

    async def detail(self, user: User, keluarga_id: str) -> KeluargaDetailOut:
        keluarga = await self._keluarga_anggota(user, keluarga_id)
        anggota_rows = await self.repo.list_anggota(keluarga_id)
        lokasi_rows = await self.repo.lokasi_semua(keluarga_id)
        lokasi_map = {row.user_id: row for row in lokasi_rows}
        bencana_list = await self.bencana_repo.aktif()
        now = datetime.now(UTC)

        anggota_out: list[AnggotaKeluargaOut] = []
        jumlah_terdampak = 0
        jumlah_waspada = 0
        jumlah_tanpa_kabar = 0
        terakhir: datetime | None = None
        for a in anggota_rows:
            lokasi = lokasi_map.get(a.user_id) if a.user_id else None
            lokasi_out = None
            if lokasi is not None:
                lokasi_out = self._lokasi_out(lokasi, bencana_list, now)
                if lokasi_out.aktif:
                    diperbarui = _aware(lokasi.diperbarui_pada)
                    if diperbarui is not None and (terakhir is None or diperbarui > terakhir):
                        terakhir = diperbarui
                    if lokasi_out.bencana.ada:
                        level = lokasi_out.bencana.level
                        if level in {LevelBencana.BESAR.value, LevelBencana.DARURAT.value}:
                            jumlah_terdampak += 1
                        else:
                            jumlah_waspada += 1
                else:
                    jumlah_tanpa_kabar += 1
            else:
                jumlah_tanpa_kabar += 1
            anggota_out.append(
                AnggotaKeluargaOut(
                    id=a.id,
                    user_id=a.user_id,
                    nama=a.nama,
                    telepon=a.telepon,
                    peran=a.peran,
                    status=a.status,
                    izin_lokasi_bencana=a.izin_lokasi_bencana,
                    adalah_saya=a.user_id == user.id,
                    lokasi=lokasi_out,
                )
            )

        detail = self._keluarga_out(keluarga, self._peran(anggota_rows, user.id))
        return KeluargaDetailOut(
            **detail.model_dump(),
            anggota=anggota_out,
            jumlah_anggota=len(anggota_out),
            jumlah_terdampak=jumlah_terdampak,
            jumlah_waspada=jumlah_waspada,
            jumlah_tanpa_kabar=jumlah_tanpa_kabar,
            terakhir_diperbarui=terakhir,
        )

    async def update(
        self, user: User, keluarga_id: str, nama: str | None,
        interval_jam: int | None, berbagi_otomatis: bool | None,
    ) -> KeluargaDetailOut:
        keluarga = await self._keluarga_anggota(user, keluarga_id)
        anggota = await self.repo.membership(keluarga_id, user.id)
        if anggota is None or anggota.peran != "owner":
            raise PermissionErrorR("Hanya pemilik workspace yang dapat mengubah pengaturan")
        if nama is not None:
            keluarga.nama = nama.strip()
        if interval_jam is not None:
            keluarga.interval_jam = interval_jam
        if berbagi_otomatis is not None:
            keluarga.berbagi_otomatis = berbagi_otomatis
        await self.session.commit()
        return await self.detail(user, keluarga_id)

    # ------------------------------------------------------------------
    # Lokasi
    # ------------------------------------------------------------------
    async def bagikan_lokasi(
        self, user: User, keluarga_id: str, lat: float, lon: float,
        akurasi_m: float | None = None, sumber: str = LOKASI_SUMBER_TERJADWAL,
    ) -> LokasiKeluargaOut:
        keluarga = await self._keluarga_anggota(user, keluarga_id)
        if sumber not in _SUMBER_VALID:
            sumber = LOKASI_SUMBER_TERJADWAL
        konsen = await self.users.get_konsen(user.id)
        if not konsen.get(KONSEN_LOKASI_KELUARGA):
            raise PermissionErrorR(
                "Setujui konsen berbagi lokasi keluarga terlebih dahulu"
            )
        await self.repo.upsert_lokasi(
            keluarga_id, user.id, lat, lon, akurasi_m=akurasi_m, sumber=sumber
        )
        # Tanda kesegaran: lokasi dianggap aktif sampai interval berikutnya + jeda.
        row = await self.repo.lokasi_user(keluarga_id, user.id)
        if row is not None:
            row.berakhir_pada = datetime.now(UTC) + timedelta(
                hours=max(1, keluarga.interval_jam), minutes=30
            )
        await self.session.commit()

        bencana_list = await self.bencana_repo.aktif()
        return self._lokasi_out(row, bencana_list, datetime.now(UTC))  # type: ignore[arg-type]

    async def hentikan_lokasi(self, user: User, keluarga_id: str) -> None:
        await self._keluarga_anggota(user, keluarga_id)
        await self.repo.hentikan_lokasi(keluarga_id, user.id)
        await self.session.commit()

    # ------------------------------------------------------------------
    # Anggota
    # ------------------------------------------------------------------
    async def undang(
        self, user: User, keluarga_id: str, email: str | None,
        telepon: str | None, nama: str | None,
    ) -> KeluargaDetailOut:
        keluarga = await self._keluarga_anggota(user, keluarga_id)
        pemanggil = await self.repo.membership(keluarga.id, user.id)
        if pemanggil is None or pemanggil.peran != "owner":
            raise PermissionErrorR("Hanya pemilik workspace yang dapat menambah anggota")

        target: User | None = None
        if email:
            target = await self.users.get_by_email(email.strip().lower())
        elif telepon:
            target = await self.session.scalar(
                select(User).where(User.telepon == telepon.strip())
            )
        if target is None:
            raise NotFoundError(
                "Akun dengan email/telepon itu belum terdaftar. Minta anggota "
                "mendaftar lalu gabung memakai kode undangan."
            )
        if target.dihapus_pada is not None:
            raise NotFoundError("Akun tidak valid")
        if await self.repo.membership(keluarga.id, target.id) is not None:
            raise ConflictError("Pengguna sudah menjadi anggota workspace ini")

        await self.repo.add_anggota(
            keluarga.id, target.id, nama or target.nama or "Anggota", target.telepon,
            peran="anggota", status="aktif",
        )
        await self.session.commit()
        return await self.detail(user, keluarga.id)

    async def keluarkan(self, user: User, keluarga_id: str, anggota_id: int) -> None:
        keluarga = await self._keluarga_anggota(user, keluarga_id)
        anggota = await self.repo.get_anggota(anggota_id)
        if anggota is None or anggota.keluarga_id != keluarga.id:
            raise NotFoundError("Anggota tidak ditemukan")
        pemanggil = await self.repo.membership(keluarga.id, user.id)
        if pemanggil is None:
            raise PermissionErrorR("Bukan anggota workspace")
        keluar_sendiri = anggota.user_id == user.id
        if not keluar_sendiri and pemanggil.peran != "owner":
            raise PermissionErrorR("Hanya pemilik workspace yang dapat mengeluarkan anggota")
        if anggota.peran == "owner":
            raise PermissionErrorR("Pemilik workspace tidak dapat dikeluarkan")
        await self.repo.delete_anggota(anggota)
        await self.session.commit()

    # ------------------------------------------------------------------
    # Bantuan
    # ------------------------------------------------------------------
    async def _kode_unik(self) -> str:
        for _ in range(8):
            kode = generate_kode_undangan()
            if await self.repo.get_by_kode(kode) is None:
                return kode
        raise ConflictError("Gagal membuat kode undangan, coba lagi")

    async def _keluarga_anggota(self, user: User, keluarga_id: str) -> Keluarga:
        keluarga = await self.repo.get(keluarga_id)
        if keluarga is None:
            raise NotFoundError("Workspace keluarga tidak ditemukan")
        if await self.repo.membership(keluarga_id, user.id) is None:
            raise PermissionErrorR("Anda bukan anggota workspace keluarga ini")
        return keluarga

    @staticmethod
    def _peran(anggota: list[AnggotaKeluarga], user_id: str) -> str:
        for a in anggota:
            if a.user_id == user_id:
                return a.peran
        return "anggota"

    @staticmethod
    def _keluarga_out(keluarga: Keluarga, peran: str) -> KeluargaOut:
        return KeluargaOut(
            id=keluarga.id,
            nama=keluarga.nama,
            kode_undangan=keluarga.kode_undangan,
            owner_user_id=keluarga.owner_user_id,
            interval_jam=keluarga.interval_jam,
            berbagi_otomatis=keluarga.berbagi_otomatis,
            peran_saya=peran,
        )

    @staticmethod
    def _lokasi_out(
        lokasi: LokasiKeluarga, bencana_list: list[Bencana], now: datetime
    ) -> LokasiKeluargaOut:
        berakhir = _aware(lokasi.berakhir_pada)
        aktif = berakhir is None or berakhir > now
        return LokasiKeluargaOut(
            lat=lokasi.lat,
            lon=lokasi.lon,
            akurasi_m=lokasi.akurasi_m,
            sumber=lokasi.sumber,
            diperbarui_pada=_aware(lokasi.diperbarui_pada),
            berakhir_pada=berakhir,
            aktif=aktif,
            bencana=KeluargaService._cari_bencana(lokasi.lat, lokasi.lon, bencana_list),
        )

    @staticmethod
    def _cari_bencana(lat: float, lon: float, bencana_list: list[Bencana]) -> BencanaRingkasOut:
        terbaik: BencanaRingkasOut | None = None
        for b in bencana_list:
            if b.lat is None or b.lon is None:
                continue
            jarak = haversine_km(b.lat, b.lon, lat, lon)
            radius = b.radius_terdampak_km or radius_terdampak(b.magnitudo or 0.0)
            if jarak > radius:
                continue
            kandidat = BencanaRingkasOut(
                ada=True,
                bencana_id=b.id,
                level=b.level,
                judul=b.judul,
                jarak_km=round(jarak, 1),
                potensi_tsunami=bool(b.potensi_tsunami),
            )
            if terbaik is None:
                terbaik = kandidat
                continue
            if _urut_level(kandidat.level) > _urut_level(terbaik.level):
                terbaik = kandidat
            elif (
                _urut_level(kandidat.level) == _urut_level(terbaik.level)
                and (kandidat.jarak_km or 0) < (terbaik.jarak_km or 0)
            ):
                terbaik = kandidat
        return terbaik or BencanaRingkasOut(ada=False)


__all__ = ["KeluargaService"]
