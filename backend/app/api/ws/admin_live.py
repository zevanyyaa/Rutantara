"""WS /ws/admin/live - pantau posisi user (setiap akses diaudit)."""

from __future__ import annotations

import asyncio

import structlog
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.config.constants import Role
from app.db.session import async_session_factory
from app.realtime.ws_auth import authenticate_ws
from app.repositories.bencana import BencanaRepository
from app.services.audit import AuditService
from app.services.live import LiveService

router = APIRouter()
log = structlog.get_logger(__name__)


@router.websocket("/ws/admin/live")
async def ws_admin_live(websocket: WebSocket) -> None:
    async with async_session_factory() as session:
        user = await authenticate_ws(websocket, session)
        if user is None or user.role not in (Role.ADMIN.value, Role.PETUGAS.value):
            await websocket.close(code=4403)
            return
        await websocket.accept()
        audit = AuditService(session)
        svc = LiveService(session)
        try:
            while True:
                bencana = await BencanaRepository(session).aktif_terbaru()
                aktif = bencana is not None and bencana.level in ("besar", "darurat")
                if aktif:
                    # audit setiap putaran akses posisi user
                    await audit.log_location_access(
                        actor_id=user.id, actor_role=user.role, target_user_id=None,
                        alasan="pantau live (ws admin)",
                    )
                    posisi = await svc.positions_for_staff(bencana.id)
                    agregat = await svc.aggregated_density(bencana.id)
                    await websocket.send_json(
                        {"tipe": "posisi", "aktif": True, "posisi": posisi, "agregat": agregat}
                    )
                else:
                    await websocket.send_json(
                        {"tipe": "posisi", "aktif": False, "posisi": [], "agregat": []}
                    )
                await asyncio.sleep(5)
        except WebSocketDisconnect:
            pass
        except Exception:  # noqa: BLE001
            log.exception("ws_admin_live_error")
