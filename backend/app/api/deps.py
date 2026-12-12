"""Dependency injection FastAPI: DB session, autentikasi, RBAC."""

from __future__ import annotations

from collections.abc import AsyncIterator

from fastapi import Depends, Header, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.constants import Role
from app.core.exceptions import AuthError, PermissionErrorR
from app.core.permissions import Aksi, Principal
from app.core.security import decode_token, hash_api_key
from app.db.session import get_session
from app.models.apikey import ApiKey
from app.models.user import User
from app.repositories.user import UserRepository


async def db_session() -> AsyncIterator[AsyncSession]:
    async for s in get_session():
        yield s


def _extract_bearer(request: Request) -> str | None:
    auth = request.headers.get("Authorization")
    if auth and auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return None


async def get_current_user(
    request: Request,
    session: AsyncSession = Depends(db_session),
) -> User:
    token = _extract_bearer(request)
    if not token:
        raise AuthError("Token tidak ada")
    payload = decode_token(token, expected_type="access")
    user = await UserRepository(session).get(payload["sub"])
    if user is None or not user.is_aktif or user.dihapus_pada is not None:
        raise AuthError("Pengguna tidak valid")
    request.state.user_id = user.id
    request.state.role = user.role
    return user


async def get_principal(user: User = Depends(get_current_user)) -> Principal:
    return Principal(
        user_id=user.id,
        role=user.role,
        wilayah_tugas=user.wilayah_tugas,
        instansi_id=user.instansi_id,
    )


def require(aksi: Aksi):
    """Dependency factory untuk cek izin."""

    async def _checker(principal: Principal = Depends(get_principal)) -> Principal:
        principal.require(aksi)
        return principal

    return _checker


async def require_staff(principal: Principal = Depends(get_principal)) -> Principal:
    if not principal.is_staff:
        raise PermissionErrorR("Butuh akses petugas/admin")
    return principal


async def require_admin(principal: Principal = Depends(get_principal)) -> Principal:
    if not principal.is_admin:
        raise PermissionErrorR("Butuh akses admin")
    return principal


async def get_api_key_user(
    session: AsyncSession = Depends(db_session),
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    authorization: str | None = Header(default=None),
) -> dict:
    """Autentikasi via API key (integrasi) atau JWT."""
    if x_api_key:
        key_hash = hash_api_key(x_api_key)
        from sqlalchemy import select

        row = await session.scalar(select(ApiKey).where(ApiKey.key_hash == key_hash))
        if row is None or not row.is_aktif:
            raise AuthError("API key tidak valid")
        return {"tipe": "apikey", "id": row.id, "scope": row.scope or []}
    if authorization and authorization.lower().startswith("bearer "):
        payload = decode_token(authorization[7:].strip(), expected_type="access")
        return {"tipe": "user", "id": payload["sub"], "role": payload.get("role")}
    raise AuthError("Butuh API key atau Bearer token")


def is_admin_role(role: str) -> bool:
    return role == Role.ADMIN.value
