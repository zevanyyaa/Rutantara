"""Helper cache ringkas di atas CacheManager."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Awaitable, Callable
from functools import wraps
from typing import Any, TypeVar

from app.config.settings import get_settings
from app.db.redis import get_cache

T = TypeVar("T")


def make_key(prefix: str, *parts: Any) -> str:
    """Bangun cache key deterministik."""
    raw = ":".join(str(p) for p in parts)
    digest = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]  # noqa: S324
    return f"rutantara:{prefix}:{digest}"


async def cached_json(
    key: str,
    loader: Callable[[], Awaitable[T]],
    ttl: int | None = None,
) -> T:
    """Ambil dari cache atau jalankan loader lalu simpan."""
    cache = get_cache()
    hit = await cache.get_json(key)
    if hit is not None:
        return hit  # type: ignore[return-value]
    value = await loader()
    ttl = ttl if ttl is not None else get_settings().redis_cache_ttl
    try:
        await cache.set_json(key, value, ttl)
    except (TypeError, ValueError):
        pass
    return value


def cached_method(prefix: str, ttl: int | None = None) -> Callable:
    """Decorator untuk metod async: cache berdasarkan argumen."""

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            key = make_key(prefix, kwargs, args[1:] if args else ())
            return await cached_json(key, lambda: func(*args, **kwargs), ttl)

        return wrapper

    return decorator


async def invalidate(prefix: str, *parts: Any) -> None:
    await get_cache().delete(make_key(prefix, *parts))


def dump(obj: Any) -> str:
    return json.dumps(obj, default=str, ensure_ascii=False)
