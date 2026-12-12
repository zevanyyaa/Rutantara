"""Autentikasi WebSocket via query token."""

from __future__ import annotations

from fastapi import WebSocket
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decode_token
from app.models.user import User
from app.repositories.user import UserRepository


async def authenticate_ws(websocket: WebSocket, session: AsyncSession) -> User | None:
    token = websocket.query_params.get("token")
    if not token:
        return None
    try:
        payload = decode_token(token, expected_type="access")
    except Exception:  # noqa: BLE001
        return None
    user = await UserRepository(session).get(payload["sub"])
    if user is None or not user.is_aktif:
        return None
    return user
