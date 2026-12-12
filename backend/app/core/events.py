"""Bus event internal (pub/sub in-process + Redis broadcast)."""

from __future__ import annotations

import asyncio
import json
from collections import defaultdict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from os import getpid
from typing import Any
from uuid import uuid4

import structlog
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.config.settings import get_settings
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
        self._instance_id = uuid4().hex

    def subscribe(self, tipe: str, handler: Handler) -> None:
        self._handlers[tipe].append(handler)

    def subscribe_many(self, tipe: str, handlers: list[Handler]) -> None:
        self._handlers[tipe].extend(handlers)

    async def _dispatch(self, event: Event) -> None:
        handlers = self._handlers.get(event.tipe, []) + self._handlers.get("*", [])
        for handler in handlers:
            try:
                await handler(event)
            except Exception:  # noqa: BLE001
                log.exception("event_handler_error", tipe=event.tipe)

    @property
    def _origin(self) -> str:
        return f"{getpid()}:{self._instance_id}"

    async def publish(self, tipe: str, data: dict[str, Any]) -> Event:
        event = Event(tipe=tipe, data=data)
        await self._dispatch(event)
        try:
            await get_cache().publish(CHANNEL_GEMPA, {
                "tipe": tipe, "data": data, "origin": self._origin,
            })
        except Exception:  # noqa: BLE001
            log.warning("event_redis_publish_failed", tipe=tipe)
        return event

    async def listen_redis(self) -> None:
        url = get_settings().redis_url
        while True:
            try:
                async with Redis.from_url(url, socket_connect_timeout=3) as client:
                    async with client.pubsub(ignore_subscribe_messages=True) as subscription:
                        await subscription.subscribe(CHANNEL_GEMPA)
                        async for message in subscription.listen():
                            try:
                                event = json.loads(message["data"])
                            except (TypeError, ValueError):
                                continue
                            if not isinstance(event, dict) or event.get("origin") == self._origin:
                                continue
                            tipe, data = event.get("tipe"), event.get("data")
                            if isinstance(tipe, str) and isinstance(data, dict):
                                await self._dispatch(Event(tipe, data))
            except (RedisError, OSError):
                await asyncio.sleep(5)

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
