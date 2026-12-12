"""Manajemen koneksi WebSocket (lokasi & notif)."""

from __future__ import annotations

import asyncio
from collections import defaultdict

import structlog
from fastapi import WebSocket

log = structlog.get_logger(__name__)


class WSManager:
    """Kumpulan koneksi per user untuk notif, dan per-staff untuk live."""

    def __init__(self) -> None:
        self._notif: dict[str, set[WebSocket]] = defaultdict(set)
        self._live: dict[str, set[WebSocket]] = defaultdict(set)  # user_id -> sockets
        self._lock = asyncio.Lock()

    async def connect_notif(self, user_id: str, ws: WebSocket) -> None:
        await ws.accept()
        async with self._lock:
            self._notif[user_id].add(ws)

    async def connect_live(self, user_id: str, ws: WebSocket) -> None:
        await ws.accept()
        async with self._lock:
            self._live[user_id].add(ws)

    async def disconnect_notif(self, user_id: str, ws: WebSocket) -> None:
        async with self._lock:
            self._notif[user_id].discard(ws)
            if not self._notif[user_id]:
                self._notif.pop(user_id, None)

    async def disconnect_live(self, user_id: str, ws: WebSocket) -> None:
        async with self._lock:
            self._live[user_id].discard(ws)
            if not self._live[user_id]:
                self._live.pop(user_id, None)

    async def send_to_user(self, user_id: str, message: dict) -> int:
        sent = 0
        for ws in list(self._notif.get(user_id, [])):
            try:
                await ws.send_json(message)
                sent += 1
            except Exception:  # noqa: BLE001
                await self.disconnect_notif(user_id, ws)
        return sent

    async def broadcast_all(self, message: dict) -> None:
        for uid in list(self._notif.keys()):
            await self.send_to_user(uid, message)

    @property
    def notif_count(self) -> int:
        return sum(len(v) for v in self._notif.values())

    @property
    def live_count(self) -> int:
        return sum(len(v) for v in self._live.values())


ws_manager = WSManager()
