"""Layanan audit: catat aksi admin & akses lokasi."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.audit import AuditRepository


class AuditService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = AuditRepository(session)

    async def log(
        self,
        aksi: str,
        actor_id: str | None = None,
        actor_role: str | None = None,
        entitas: str | None = None,
        entitas_id: str | None = None,
        target_user_id: str | None = None,
        alasan: str | None = None,
        ip: str | None = None,
        user_agent: str | None = None,
        request_id: str | None = None,
        detail: dict | None = None,
        commit: bool = True,
    ) -> None:
        await self.repo.add(
            aksi=aksi,
            actor_id=actor_id,
            actor_role=actor_role,
            entitas=entitas,
            entitas_id=entitas_id,
            target_user_id=target_user_id,
            alasan=alasan,
            ip=ip,
            user_agent=user_agent,
            request_id=request_id,
            detail=detail,
        )
        if commit:
            await self.session.commit()

    async def query(self, **kwargs):
        return await self.repo.query(**kwargs)

    async def log_location_access(
        self,
        actor_id: str,
        actor_role: str,
        target_user_id: str | None,
        alasan: str,
        request_id: str | None = None,
        ip: str | None = None,
    ) -> None:
        await self.log(
            aksi="view_location",
            actor_id=actor_id,
            actor_role=actor_role,
            entitas="live_lokasi",
            target_user_id=target_user_id,
            alasan=alasan,
            request_id=request_id,
            ip=ip,
        )
