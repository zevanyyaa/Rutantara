"""Endpoint status, riwayat, rute, titik aman, pesisir."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from typing import Literal
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import db_session, get_current_user
from app.core.rate_limit import limiter
from app.domain.routing.open_area import JENIS_LABEL
from app.domain.geo.polygon import inside_pesisir, inside_zona_tsunami
from app.models.user import User
from app.repositories.bencana import BencanaRepository
from app.repositories.laporan import LaporanRepository
from app.schemas.routing import (
    PesisirStatusOut,
    RuangTerbukaOut,
    RuangTerbukaOutRoot,
    RuteOut,
    TitikAmanOut,
)
from app.services.routing import RoutingService
from app.services.user import UserService

router = APIRouter(prefix="/user", tags=["user"])


@router.get("/status")
async def status(user: User = Depends(get_current_user), session: AsyncSession = Depends(db_session)):
    return await UserService(session).status_ringkas(user)


@router.get("/riwayat")
async def riwayat(user: User = Depends(get_current_user), session: AsyncSession = Depends(db_session)):
    lap = await LaporanRepository(session).riwayat_user(user.id)
    return [
        {
            "id": d.id,
            "jenis": d.jenis,
            "intensitas": d.intensitas,
            "wilayah": d.wilayah,
            "status": d.status,
            "waktu_lapor": d.waktu_lapor.isoformat() if d.waktu_lapor else None,
        }
        for d in lap
    ]


@router.get("/rute/aman", response_model=RuteOut)
async def rute_aman(
    lat: float = Query(..., ge=-90, le=90),
    lon: float = Query(..., ge=-180, le=180),
    mode: Literal["foot", "bike", "car"] = Query("foot"),
    jenis: str | None = None,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(db_session),
):
    svc = RoutingService(session)
    bencana = await BencanaRepository(session).aktif_dekat(lat, lon)
    dekat_pantai = inside_pesisir(lon, lat) or inside_zona_tsunami(lon, lat)
    tsunami_mode = bool(bencana and bencana.potensi_tsunami and dekat_pantai)
    result = await svc.search(lat, lon, mode=mode, jenis=jenis, tsunami_mode=tsunami_mode)
    routes = result.routes
    details = dict(status=result.status, pesan=result.pesan, radius_km=result.radius_km,
                   wilayah=result.wilayah, jumlah_kandidat=result.jumlah_kandidat)
    if not routes:
        return RuteOut(**details)
    top = routes[0]
    alternatif = []
    for opt in routes[1:]:
        alternatif.append(
            {
                "tujuan": {
                    "id": opt.tujuan.id, "nama": opt.tujuan.nama, "jenis": opt.tujuan.jenis,
                    "lat": opt.tujuan.lat, "lon": opt.tujuan.lon,
                    "elevasi_m": opt.tujuan.elevasi_m, "kapasitas": opt.tujuan.kapasitas,
                    "alamat": opt.tujuan.alamat, "wilayah": opt.tujuan.wilayah,
                },
                "jarak_m": opt.jarak_m, "durasi_detik": opt.durasi_detik,
                "geometri": opt.geometri, "mode": opt.mode, "sumber": opt.sumber,
                "skor": opt.skor, "risiko": opt.risiko, "petunjuk": opt.petunjuk,
            }
        )
    return RuteOut(
        **details,
        utama={
            "tujuan": {
                "id": top.tujuan.id, "nama": top.tujuan.nama, "jenis": top.tujuan.jenis,
                "lat": top.tujuan.lat, "lon": top.tujuan.lon,
                "elevasi_m": top.tujuan.elevasi_m, "kapasitas": top.tujuan.kapasitas,
                "alamat": top.tujuan.alamat, "wilayah": top.tujuan.wilayah,
            },
            "jarak_m": top.jarak_m, "durasi_detik": top.durasi_detik,
            "geometri": top.geometri, "mode": top.mode, "sumber": top.sumber,
            "skor": top.skor, "risiko": top.risiko, "petunjuk": top.petunjuk,
        },
        alternatif=alternatif,
    )


def _ruang_terbuka_limit(endpoint):
    # Each new coordinate costs an Overpass call and a worker thread.
    return limiter.limit("6/minute")(endpoint) if limiter else endpoint


@router.get("/rute/ruang-terbuka", response_model=RuangTerbukaOutRoot)
@_ruang_terbuka_limit
async def rute_ruang_terbuka(
    request: Request,
    lat: float = Query(..., ge=-90, le=90),
    lon: float = Query(..., ge=-180, le=180),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(db_session),
):
    """Ruang terbuka terdekat yang jauh dari bangunan tinggi + rute jalan kaki.

    Dipakai saat gempa: pengguna menekan tombol, sistem menampilkan lokasi
    terbuka terdekat yang aman dari bangunan tinggi beserta rute jalannya.
    """
    svc = RoutingService(session)
    hasil = await svc.search_open_area(lat, lon)
    lokasi = [
        RuangTerbukaOut(
            id=item.area.id,
            nama=item.area.label(),
            jenis=item.area.jenis,
            label_jenis=JENIS_LABEL.get(item.area.jenis, "Ruang terbuka"),
            lat=item.area.lat,
            lon=item.area.lon,
            luas_m2=item.area.luas_m2,
            jarak_bangunan_m=item.area.jarak_bangunan_m,
            tinggi_bangunan_m=item.area.tinggi_bangunan_m,
            jarak_aman_m=item.area.jarak_aman_m,
            aman=item.area.aman,
            penalti=item.area.penalti,
            alasan_penalti=item.area.alasan_penalti,
            skor=item.skor,
            jarak_user_m=item.area.jarak_user_m,
            jarak_rute_m=item.jarak_m or None,
            durasi_detik=item.durasi_detik or None,
            geometri=item.geometri,
            sumber_rute=item.sumber,
            petunjuk=item.petunjuk,
        )
        for item in hasil.lokasi
    ]
    return RuangTerbukaOutRoot(
        lokasi=lokasi,
        status=hasil.status,
        pesan=hasil.pesan,
        radius_m=hasil.radius_m,
        jumlah_kandidat=hasil.jumlah_kandidat,
        disclaimer=hasil.disclaimer,
    )


@router.get("/titik-aman/terdekat", response_model=list[TitikAmanOut])
async def titik_aman_terdekat(
    lat: float = Query(..., ge=-90, le=90),
    lon: float = Query(..., ge=-180, le=180),
    jenis: str | None = None,
    limit: int = Query(10, ge=1, le=50),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(db_session),
):
    svc = RoutingService(session)
    ranked = await svc.terdekat(lat, lon, jenis=jenis, limit=limit)
    return [
        TitikAmanOut(
            id=p.id, nama=p.nama, jenis=p.jenis, lat=p.lat, lon=p.lon,
            elevasi_m=p.elevasi_m, kapasitas=p.kapasitas, alamat=p.alamat,
            wilayah=p.wilayah,
        )
        for p, jarak_km in ranked
    ]


@router.get("/pesisir/status", response_model=PesisirStatusOut)
async def pesisir_status(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(db_session),
):
    result = await UserService(session).pesisir_status(user)
    return result
