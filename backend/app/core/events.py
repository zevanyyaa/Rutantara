"""Bus event internal (pub/sub in-process + Redis broadcast)."""

from __future__ import annotations

import asyncio
from collections import defaultdict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import structlog

from app.db.redis import get_cache

log = structlog.get_logger(__name__)

CHANNEL_GEMPA = "rutantara:gempa"
CHANNEL_BENCANA = "rutantara:bencana"
CHANNEL_ALERT = "rutantara:alert"


@dataclass
class Event:
    tipe: str
    data: dict[str, Any]
    waktu: datetime = field(default_factory=lambda: datetime.now(UTC))


Handler = Callable[[Event], Awaitable[None]]


class EventBus:
    """Bus event sederhana untuk komunikasi antar-komponen."""

    def __init__(self) -> None:
        self._handlers: dict[str, list[Handler]] = defaultdict(list)

    def subscribe(self, tipe: str, handler: Handler) -> None:
        self._handlers[tipe].append(handler)

    def subscribe_many(self, tipe: str, handlers: list[Handler]) -> None:
        self._handlers[tipe].extend(handlers)

    async def publish(self, tipe: str, data: dict[str, Any]) -> Event:
        event = Event(tipe=tipe, data=data)
        handlers = self._handlers.get(tipe, []) + self._handlers.get("*", [])
        for handler in handlers:
            try:
                await handler(event)
            except Exception:  # noqa: BLE001
                log.exception("event_handler_error", tipe=tipe)
        # broadcast ke Redis untuk proses realtime/worker lain
        try:
            await get_cache().publish(CHANNEL_GEMPA, {"tipe": tipe, **data})
        except Exception:  # noqa: BLE001
            pass
        return event

    async def publish_many(self, events: list[tuple[str, dict[str, Any]]]) -> None:
        await asyncio.gather(*(self.publish(t, d) for t, d in events))


bus = EventBus()

# ---------------------------------------------------------------
# Stream queues (SSE / WebSocket broadcast in-process)
# ---------------------------------------------------------------
_stream_queues: set[asyncio.Queue] = set()


def register_stream() -> asyncio.Queue:
    q: asyncio.Queue = asyncio.Queue(maxsize=1000)
    _stream_queues.add(q)
    return q


def unregister_stream(q: asyncio.Queue) -> None:
    _stream_queues.discard(q)


async def _broadcast_to_streams(event: Event) -> None:
    if event.tipe not in (EV_GEMPA_BARU, EV_GEMPA_UPDATE, EV_BENCANA_LEVEL):
        return
    payload = {"tipe": event.tipe, "data": event.data}
    for q in list(_stream_queues):
        try:
            q.put_nowait(payload)
        except asyncio.QueueFull:
            pass


bus.subscribe("*", _broadcast_to_streams)

# Nama event
EV_GEMPA_BARU = "gempa.baru"
EV_GEMPA_UPDATE = "gempa.update"
EV_BENCANA_LEVEL = "bencana.level"
EV_BENCANA_MULAI = "bencana.mulai"
EV_BENCANA_SELESAI = "bencana.selesai"
EV_ALERT_TERKIRIM = "alert.terkirim"
EV_LOKASI_UPDATE = "lokasi.update"
EV_LAPORAN_BARU = "laporan.baru"
