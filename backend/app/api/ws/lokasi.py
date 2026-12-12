"""WS /ws/lokasi - kirim posisi live (ditolak jika tidak darurat / tanpa konsen)."""

from __future__ import annotations

import structlog
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.db.session import async_session_factory
from app.realtime.ws_auth import authenticate_ws
from app.services.live import LiveService

router = APIRouter()
log = structlog.get_logger(__name__)


@router.websocket("/ws/lokasi")
async def ws_lokasi(websocket: WebSocket) -> None:
    async with async_session_factory() as session:
        user = await authenticate_ws(websocket, session)
        if user is None:
            await websocket.close(code=4401)
            return
        await websocket.accept()
        svc = LiveService(session)
        allowed, alasan, _ = await svc.can_share(user.id)
        await websocket.send_json({"tipe": "status", "diizinkan": allowed, "alasan": alasan})
        try:
            while True:
                data = await websocket.receive_json()
                if data.get("tipe") != "posisi":
                    continue
                lat = data.get("lat")
                lon = data.get("lon")
                if lat is None or lon is None:
                    await websocket.send_json({"tipe": "error", "pesan": "lat/lon wajib"})
                    continue
                try:
                    await svc.update_position(
                        user.id, float(lat), float(lon), data.get("akurasi_m")
                    )
                    await websocket.send_json({"tipe": "ok", "pesan": "posisi diterima"})
                except Exception as exc:  # noqa: BLE001
                    await websocket.send_json(
                        {"tipe": "ditolak", "pesan": str(exc)}
                    )
        except WebSocketDisconnect:
            log.info("ws_lokasi_disconnect", user=user.id)
