"""Endpoint profil & konsen pengguna."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.settings import get_settings
from app.api.deps import db_session, get_current_user
from app.models.user import User
from app.repositories.user import UserRepository
from app.schemas.user import (
    KonsenIn,
    KonsenOut,
    KontakUpdate,
    PerangkatIn,
    PushSubscribeIn,
    UserMeUpdate,
    UserOut,
)
from app.services.user import UserService

router = APIRouter(prefix="/user", tags=["user"])


@router.get("/me", response_model=UserOut)
async def get_me(user: User = Depends(get_current_user)):
    return user


@router.put("/me", response_model=UserOut)
async def update_me(
    body: UserMeUpdate,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(db_session),
):
    repo = UserRepository(session)
    await repo.update(user, **body.model_dump(exclude_unset=True))
    await session.commit()
    await UserService(session).update_pesisir_flag(user)
    return user


@router.get("/kontak", response_model=UserOut)
async def get_kontak(user: User = Depends(get_current_user)):
    return user


@router.put("/kontak", response_model=UserOut)
async def update_kontak(
    body: KontakUpdate,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(db_session),
):
    repo = UserRepository(session)
    await repo.update(user, **body.model_dump(exclude_unset=True))
    await session.commit()
    return user


@router.get("/konsen", response_model=list[KonsenOut])
async def get_konsen(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(db_session),
):
    mapping = await UserRepository(session).get_konsen(user.id)
    return [KonsenOut(jenis=k, disetujui=v, versi_kebijakan="1.0") for k, v in mapping.items()]


@router.post("/konsen", response_model=KonsenOut)
async def set_konsen(
    body: KonsenIn,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(db_session),
):
    row = await UserRepository(session).set_konsen(
        user.id, body.jenis, body.disetujui, body.versi_kebijakan
    )
    await session.commit()
    return KonsenOut(
        jenis=row.jenis, disetujui=row.disetujui, versi_kebijakan=row.versi_kebijakan,
        waktu_setuju=row.waktu_setuju,
    )


@router.get("/push/config")
async def push_config(user: User = Depends(get_current_user)):
    settings = get_settings()
    key = settings.vapid_public_key if settings.vapid_private_key else ""
    return {"vapid_public_key": key}


@router.post("/push/subscribe")
async def subscribe_push(
    body: PushSubscribeIn,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(db_session),
):
    repo = UserRepository(session)
    await repo.add_push(
        user.id, body.endpoint, body.keys.get("p256dh", ""), body.keys.get("auth", ""),
        body.user_agent,
    )
    await repo.set_konsen(user.id, "alert_push", True)
    await session.commit()
    return {"pesan": "Langganan push tersimpan."}


@router.post("/perangkat")
async def add_perangkat(
    body: PerangkatIn,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(db_session),
):
    await UserRepository(session).add_perangkat(
        user.id, body.nama, body.platform, body.push_enabled
    )
    await session.commit()
    return {"pesan": "Perangkat terdaftar."}
