"""SSE stream gempa baru."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator

from fastapi import APIRouter, Request
from sse_starlette.sse import EventSourceResponse

from app.core.events import register_stream, unregister_stream

router = APIRouter(tags=["stream"])


async def _event_generator(request: Request, queue: asyncio.Queue) -> AsyncIterator[dict]:
    yield {"event": "ping", "data": json.dumps({"pesan": "terhubung"})}
    try:
        while True:
            if await request.is_disconnected():
                break
            try:
                event = await asyncio.wait_for(queue.get(), timeout=25)
            except TimeoutError:
                yield {"event": "ping", "data": json.dumps({"pesan": "keepalive"})}
                continue
            yield {"event": event["tipe"], "data": json.dumps(event["data"], default=str)}
    finally:
        unregister_stream(queue)


@router.get("/stream")
async def stream_gempa(request: Request):
    queue = register_stream()
    return EventSourceResponse(_event_generator(request, queue))
