"""Endpoint WebSocket."""

from fastapi import APIRouter

from app.api.ws.admin_live import router as admin_live_router
from app.api.ws.lokasi import router as lokasi_router
from app.api.ws.notif import router as notif_router

ws_router = APIRouter()
ws_router.include_router(lokasi_router)
ws_router.include_router(notif_router)
ws_router.include_router(admin_live_router)

__all__ = ["ws_router"]
