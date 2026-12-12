"""Rate limiting dengan slowapi (fallback bila tidak tersedia)."""

from __future__ import annotations

from fastapi import Request

from app.config.settings import get_settings

_settings = get_settings()

try:  # pragma: no cover
    from slowapi import Limiter
    from slowapi.util import get_remote_address

    limiter = Limiter(
        key_func=get_remote_address,
        default_limits=[_settings.rate_limit_default],
        storage_uri="memory://",
        enabled=_settings.app_env != "test",
    )
    HAS_SLOWAPI = True
except Exception:  # pragma: no cover
    limiter = None
    HAS_SLOWAPI = False

    def get_remote_address(request: Request) -> str:  # noqa: ARG001
        return "unknown"


def user_or_ip_key(request: Request) -> str:
    """Key rate-limit per user jika login, selain itu per IP."""
    user = getattr(request.state, "user_id", None)
    if user:
        return f"user:{user}"
    return get_remote_address(request)


AUTH_LIMIT = _settings.rate_limit_auth
