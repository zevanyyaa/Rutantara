"""Endpoint health & metrics."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app import __version__
from app.api.deps import db_session
from app.schemas.geo import HealthOut, SumberStatusOut

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthOut)
async def health(session: AsyncSession = Depends(db_session)):
    db_status = "ok"
    try:
        await session.execute(text("SELECT 1"))
    except Exception:  # noqa: BLE001
        db_status = "error"

    redis_status = "ok"
    try:
        from app.db.redis import get_cache

        cache = get_cache()
        # cache manager fallback in-memory -> tetap ok
        await cache.set_json("health:ping", {"t": 1}, 5)
        redis_status = "ok"
    except Exception:  # noqa: BLE001
        redis_status = "degraded"

    sumber = []
    try:
        from app.repositories.sumber import SumberRepository

        rows = await SumberRepository(session).all()
        sumber = [SumberStatusOut.model_validate(r) for r in rows]
    except Exception:  # noqa: BLE001
        pass

    return HealthOut(
        status="ok" if db_status == "ok" else "degraded",
        versi=__version__,
        db=db_status,
        redis=redis_status,
        sumber=sumber,
    )


@router.get("/metrics")
async def metrics():
    try:
        from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
    except ImportError:
        return Response("metrics tidak tersedia", media_type="text/plain", status_code=503)
    from app.config.settings import get_settings

    if not get_settings().metrics_enabled:
        return Response("metrics nonaktif", media_type="text/plain", status_code=404)
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
