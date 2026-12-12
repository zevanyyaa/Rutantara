"""Broadcaster event -> WebSocket notif."""

from __future__ import annotations

import structlog

from app.core.events import EV_BENCANA_LEVEL, EV_BENCANA_MULAI, EV_GEMPA_BARU, bus
from app.realtime.ws_manager import ws_manager

log = structlog.get_logger(__name__)


async def _on_gempa(event) -> None:
    await ws_manager.broadcast_all(
        {"tipe": EV_GEMPA_BARU, "data": event.data}
    )


async def _on_bencana(event) -> None:
    await ws_manager.broadcast_all(
        {"tipe": "bencana", "data": event.data}
    )


def install() -> None:
    """Daftarkan handler broadcast ke event bus."""
    bus.subscribe(EV_GEMPA_BARU, _on_gempa)
    bus.subscribe(EV_BENCANA_MULAI, _on_bencana)
    bus.subscribe(EV_BENCANA_LEVEL, _on_bencana)


install()
