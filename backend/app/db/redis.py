"""Klien Redis (cache, pub/sub, antrean) dengan fallback in-memory."""

from __future__ import annotations

import json
import time
from asyncio import Lock
from typing import Any

from app.config.settings import get_settings

_settings = get_settings()

try:  # pragma: no cover - import guard
    import redis.asyncio as aioredis
except Exception:  # pragma: no cover
    aioredis = None


class InMemoryCache:
    """Fallback cache sederhana saat Redis tidak tersedia (dev/test)."""

    def __init__(self) -> None:
        self._store: dict[str, tuple[str, float | None]] = {}

    async def get(self, key: str) -> str | None:
        item = self._store.get(key)
        if not item:
            return None
        value, exp = item
        if exp is not None and exp < time.time():
            self._store.pop(key, None)
            return None
        return value

    async def set(self, key: str, value: str, ex: int | None = None) -> None:
        self._store[key] = (value, time.time() + ex if ex else None)

    async def delete(self, *keys: str) -> None:
        for k in keys:
            self._store.pop(k, None)


class CacheManager:
    """Wrapper cache JSON dengan fallback in-memory."""

    def __init__(self) -> None:
        self._redis: Any = None
        self._memory = InMemoryCache()
        self._retry_after = 0.0
        self._connect_lock = Lock()

    async def _client(self) -> Any:
        async with self._connect_lock:
            if self._redis is not None or aioredis is None or time.monotonic() < self._retry_after:
                return self._redis
            client = aioredis.from_url(
                _settings.redis_url, decode_responses=True, socket_connect_timeout=3
            )
            try:
                await client.ping()
            except Exception:
                self._retry_after = time.monotonic() + 15
                await client.aclose()
                return None
            self._redis = client
            return client

    async def get_json(self, key: str) -> Any | None:
        client = await self._client()
        raw = await client.get(key) if client else await self._memory.get(key)
        if raw is None:
            return None
        try:
            return json.loads(raw)
        except (TypeError, ValueError):
            return None

    async def set_json(self, key: str, value: Any, ttl: int | None = None) -> None:
        raw = json.dumps(value, default=str, ensure_ascii=False)
        ttl = ttl if ttl is not None else _settings.redis_cache_ttl
        client = await self._client()
        if client:
            await client.set(key, raw, ex=ttl)
        else:
            await self._memory.set(key, raw, ex=ttl)

    async def delete(self, *keys: str) -> None:
        client = await self._client()
        if client:
            await client.delete(*keys)
        else:
            await self._memory.delete(*keys)

    async def publish(self, channel: str, message: Any) -> None:
        client = await self._client()
        if client:
            await client.publish(channel, json.dumps(message, default=str))

    async def close(self) -> None:
        if self._redis is not None:
            await self._redis.aclose()
            self._redis = None


cache = CacheManager()


def get_cache() -> CacheManager:
    return cache
