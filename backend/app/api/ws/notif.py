"""WS /ws/notif - notifikasi realtime per user."""

from __future__ import annotations

import asyncio

import structlog
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.db.session import async_session_factory
from app.realtime.ws_auth import authenticate_ws
from app.realtime.ws_manager import ws_manager

router = APIRouter()
log = structlog.get_logger(__name__)


@router.websocket("/ws/notif")
async def ws_notif(websocket: WebSocket) -> None:
    async with async_session_factory() as session:
        user = await authenticate_ws(websocket, session)
    if user is None:
        await websocket.close(code=4401)
        return
    await ws_manager.connect_notif(user.id, websocket)
    try:
        await websocket.send_json({"tipe": "terhubung", "user_id": user.id})
        while True:
            # keepalive: tunggu pesan atau timeout
            try:
                await asyncio.wait_for(websocket.receive_text(), timeout=30)
            except TimeoutError:
                await websocket.send_json({"tipe": "ping"})
    except WebSocketDisconnect:
        pass
    finally:
        await ws_manager.disconnect_notif(user.id, websocket)
