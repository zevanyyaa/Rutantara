"""Agregator router API v1."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.auth.router import router as auth_router
from app.api.v1.integrasi.router import router as integrasi_router
from app.api.v1.public.gempa import router as gempa_router
from app.api.v1.public.geohazard import router as geohazard_router
from app.api.v1.public.health import router as health_router
from app.api.v1.public.stream import router as stream_router
from app.api.v1.public.sumber import router as sumber_router
from app.api.v1.user.keluarga import router as user_keluarga_router
from app.api.v1.user.lapor import router as user_lapor_router
from app.api.v1.user.me import router as user_me_router
from app.api.v1.user.status import router as user_status_router

admin_routers = []


def build_router() -> APIRouter:
    router = APIRouter(prefix="/api/v1")
    router.include_router(health_router)
    router.include_router(gempa_router)
    router.include_router(geohazard_router)
    router.include_router(sumber_router)
    router.include_router(stream_router)
    router.include_router(auth_router)
    router.include_router(user_me_router)
    router.include_router(user_status_router)
    router.include_router(user_lapor_router)
    router.include_router(user_keluarga_router)
    router.include_router(integrasi_router)
    for r in admin_routers:
        router.include_router(r)
    return router


def _load_admin() -> None:
    if admin_routers:
        return
    from app.api.v1.admin import bencana, dashboard, geo, misc, users

    admin_routers.extend(
        [dashboard.router, users.router, bencana.router, geo.router, misc.router]
    )


_load_admin()
api_router = build_router()
