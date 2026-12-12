"""Endpoint auth: register, verify, login, refresh, reset, hapus akun."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import db_session, get_current_user
from app.models.user import User
from app.schemas.auth import (
    LoginIn,
    RefreshIn,
    RegisterIn,
    ResetConfirmIn,
    ResetRequestIn,
    TokenPair,
    VerifyIn,
)
from app.schemas.common import PesanRespons
from app.services.auth import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=PesanRespons, status_code=201)
async def register(body: RegisterIn, session: AsyncSession = Depends(db_session)):
    svc = AuthService(session)
    await svc.register(body.email, body.password, body.nama, body.telepon)
    return PesanRespons(
        pesan="Registrasi berhasil. Silakan cek email untuk verifikasi.",
    )


@router.post("/login", response_model=TokenPair)
async def login(body: LoginIn, request: Request, session: AsyncSession = Depends(db_session)):
    svc = AuthService(session)
    _, access, refresh, expires_in = await svc.login(
        body.email, body.password, request.headers.get("user-agent")
    )
    return TokenPair(access_token=access, refresh_token=refresh, expires_in=expires_in)


@router.post("/refresh", response_model=TokenPair)
async def refresh(body: RefreshIn, request: Request, session: AsyncSession = Depends(db_session)):
    svc = AuthService(session)
    access, new_refresh, expires_in = await svc.refresh_tokens(
        body.refresh_token, request.headers.get("user-agent")
    )
    return TokenPair(access_token=access, refresh_token=new_refresh, expires_in=expires_in)


@router.post("/verify", response_model=PesanRespons)
async def verify(body: VerifyIn, session: AsyncSession = Depends(db_session)):
    await AuthService(session).verify_email(body.token)
    return PesanRespons(pesan="Email berhasil diverifikasi.")


@router.post("/reset", response_model=PesanRespons)
async def reset_request(body: ResetRequestIn, session: AsyncSession = Depends(db_session)):
    token = await AuthService(session).request_reset(body.email)
    # token dikirim via email di produksi; di sini hanya respons generik
    return PesanRespons(
        pesan="Jika email terdaftar, instruksi reset telah dikirim."
        if token is not None
        else "Jika email terdaftar, instruksi reset telah dikirim."
    )


@router.post("/reset/konfirmasi", response_model=PesanRespons)
async def reset_confirm(body: ResetConfirmIn, session: AsyncSession = Depends(db_session)):
    await AuthService(session).confirm_reset(body.token, body.password_baru)
    return PesanRespons(pesan="Password berhasil diubah. Silakan login kembali.")


@router.delete("/akun", response_model=PesanRespons)
async def hapus_akun(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(db_session),
):
    await AuthService(session).delete_account(user.id)
    return PesanRespons(pesan="Akun dan data pribadi Anda telah dihapus.")
