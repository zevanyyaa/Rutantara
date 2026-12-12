"""Endpoint admin: pengguna & instansi."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import db_session, require
from app.core.exceptions import NotFoundError
from app.core.permissions import Aksi, Principal
from app.models.organisasi import Instansi
from app.repositories.user import UserRepository
from app.schemas.admin import (
    InstansiIn,
    InstansiOut,
    UserAdminOut,
    UserAdminPatch,
)
from app.schemas.common import Halaman
from app.services.audit import AuditService
from app.utils.pagination import build, normalize

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/users", response_model=Halaman[UserAdminOut])
async def list_users(
    role: str | None = None,
    q: str | None = None,
    page: int = 1,
    size: int = 20,
    principal: Principal = Depends(require(Aksi.KELOLA_USER)),
    session: AsyncSession = Depends(db_session),
):
    page, size, _ = normalize(page, size)
    rows, total = await UserRepository(session).query(role=role, q=q, page=page, size=size)
    return Halaman(
        items=[UserAdminOut.model_validate(r) for r in rows],
        paginasi=build(total, page, size),
    )


@router.patch("/users/{user_id}", response_model=UserAdminOut)
async def patch_user(
    user_id: str,
    body: UserAdminPatch,
    request: Request,
    principal: Principal = Depends(require(Aksi.KELOLA_USER)),
    session: AsyncSession = Depends(db_session),
):
    repo = UserRepository(session)
    user = await repo.get(user_id)
    if user is None:
        raise NotFoundError("Pengguna tidak ditemukan")
    await repo.update(user, **body.model_dump(exclude_unset=True))
    await AuditService(session).log(
        aksi="admin_update_user", actor_id=principal.user_id, actor_role=principal.role,
        entitas="users", entitas_id=user_id, request_id=getattr(request.state, "request_id", None),
    )
    await session.commit()
    return UserAdminOut.model_validate(user)


@router.get("/instansi", response_model=list[InstansiOut])
async def list_instansi(
    principal: Principal = Depends(require(Aksi.KELOLA_INSTANSI)),
    session: AsyncSession = Depends(db_session),
):
    rows = (await session.scalars(select(Instansi))).all()
    return [InstansiOut.model_validate(r) for r in rows]


@router.post("/instansi", response_model=InstansiOut, status_code=201)
async def create_instansi(
    body: InstansiIn,
    request: Request,
    principal: Principal = Depends(require(Aksi.KELOLA_INSTANSI)),
    session: AsyncSession = Depends(db_session),
):
    inst = Instansi(**body.model_dump())
    session.add(inst)
    await session.flush()
    await AuditService(session).log(
        aksi="admin_create_instansi", actor_id=principal.user_id, actor_role=principal.role,
        entitas="instansi", entitas_id=str(inst.id),
        request_id=getattr(request.state, "request_id", None),
    )
    await session.commit()
    return InstansiOut.model_validate(inst)
