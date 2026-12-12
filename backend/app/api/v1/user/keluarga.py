"""Endpoint family control: workspace keluarga + lokasi berkala."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import db_session, get_current_user
from app.models.user import User
from app.schemas.keluarga import (
    AnggotaUndangIn,
    KeluargaCreateIn,
    KeluargaDetailOut,
    KeluargaGabungIn,
    KeluargaOut,
    KeluargaUpdateIn,
    LokasiKeluargaIn,
    LokasiKeluargaOut,
)
from app.services.keluarga import KeluargaService

router = APIRouter(prefix="/user/keluarga", tags=["user-keluarga"])


@router.get("", response_model=list[KeluargaOut])
async def daftar_keluarga(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(db_session),
):
    return await KeluargaService(session).daftar(user)


@router.post("", response_model=KeluargaDetailOut, status_code=status.HTTP_201_CREATED)
async def buat_keluarga(
    body: KeluargaCreateIn,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(db_session),
):
    return await KeluargaService(session).buat(user, body.nama, body.interval_jam)


@router.post("/gabung", response_model=KeluargaDetailOut)
async def gabung_keluarga(
    body: KeluargaGabungIn,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(db_session),
):
    return await KeluargaService(session).gabung(user, body.kode)


@router.get("/{keluarga_id}", response_model=KeluargaDetailOut)
async def detail_keluarga(
    keluarga_id: str,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(db_session),
):
    return await KeluargaService(session).detail(user, keluarga_id)


@router.put("/{keluarga_id}", response_model=KeluargaDetailOut)
async def ubah_keluarga(
    keluarga_id: str,
    body: KeluargaUpdateIn,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(db_session),
):
    return await KeluargaService(session).update(
        user, keluarga_id, body.nama, body.interval_jam, body.berbagi_otomatis
    )


@router.post("/{keluarga_id}/lokasi", response_model=LokasiKeluargaOut)
async def bagikan_lokasi(
    keluarga_id: str,
    body: LokasiKeluargaIn,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(db_session),
):
    return await KeluargaService(session).bagikan_lokasi(
        user, keluarga_id, body.lat, body.lon, body.akurasi_m, body.sumber
    )


@router.delete("/{keluarga_id}/lokasi", status_code=status.HTTP_204_NO_CONTENT)
async def hentikan_lokasi(
    keluarga_id: str,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(db_session),
):
    await KeluargaService(session).hentikan_lokasi(user, keluarga_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{keluarga_id}/anggota", response_model=KeluargaDetailOut)
async def undang_anggota(
    keluarga_id: str,
    body: AnggotaUndangIn,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(db_session),
):
    return await KeluargaService(session).undang(
        user, keluarga_id, body.email, body.telepon, body.nama
    )


@router.delete(
    "/{keluarga_id}/anggota/{anggota_id}", status_code=status.HTTP_204_NO_CONTENT
)
async def keluarkan_anggota(
    keluarga_id: str,
    anggota_id: int,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(db_session),
):
    await KeluargaService(session).keluarkan(user, keluarga_id, anggota_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
