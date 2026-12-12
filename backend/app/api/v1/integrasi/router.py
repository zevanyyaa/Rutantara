"""Endpoint integrasi: akses gempa via API key & webhook keluar."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import db_session, get_api_key_user
from app.models.apikey import Webhook
from app.repositories.gempa import GempaRepository
from app.schemas.gempa import GempaOut
from app.schemas.integrasi import WebhookIn, WebhookOut
from app.utils.timeutil import ensure_utc

router = APIRouter(prefix="/integrasi", tags=["integrasi"])


@router.get("/gempa", response_model=list[GempaOut])
async def integrasi_gempa(
    start: str | None = None,
    end: str | None = None,
    minMag: float | None = None,  # noqa: N803
    wilayah: str | None = None,
    size: int = 100,
    auth: dict = Depends(get_api_key_user),
    session: AsyncSession = Depends(db_session),
):
    start_dt = ensure_utc(datetime.fromisoformat(start)) if start else None
    end_dt = ensure_utc(datetime.fromisoformat(end)) if end else None
    repo = GempaRepository(session)
    rows, _ = await repo.query(
        start=start_dt, end=end_dt, min_mag=minMag, wilayah=wilayah,
        page=1, size=min(size, 500),
    )
    return rows


@router.post("/webhook", response_model=WebhookOut, status_code=201)
async def daftar_webhook(
    body: WebhookIn,
    auth: dict = Depends(get_api_key_user),
    session: AsyncSession = Depends(db_session),
):
    hook = Webhook(
        nama=(body.url.host or "Webhook")[:120],
        url=str(body.url), event=body.event, secret=body.secret,
        api_key_id=auth.get("id") if auth.get("tipe") == "apikey" else None,
    )
    session.add(hook)
    await session.commit()
    return WebhookOut(id=hook.id, url=hook.url, event=hook.event, is_aktif=hook.is_aktif)


@router.get("/webhook", response_model=list[WebhookOut])
async def list_webhook(
    auth: dict = Depends(get_api_key_user),
    session: AsyncSession = Depends(db_session),
):
    rows = (await session.scalars(select(Webhook))).all()
    return [WebhookOut(id=r.id, url=r.url, event=r.event, is_aktif=r.is_aktif) for r in rows]
